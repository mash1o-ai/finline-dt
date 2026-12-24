"""Owner-confirmed stock and REIT pricing. No outbound market requests."""
import hashlib
import json
import os
from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from .families import locked_write, mutation_identity
from .inventory import owned_instrument
from .storage import begin_snapshot

Price = Annotated[str, Field(pattern=r"^[0-9]{1,12}(\.[0-9]{1,8})?$")]
Units = Annotated[str, Field(pattern=r"^[0-9]{1,14}(\.[0-9]{1,8})?$")]
MAX_AGE = 86400


class Identity(BaseModel, extra="forbid"):
    symbol: str = Field(pattern=r"^[A-Z0-9][A-Z0-9.&-]{0,23}$")
    exchange: Literal["NSE", "BSE", "NASDAQ", "NYSE"]
    currency: Literal["INR", "USD"]

    @model_validator(mode="after")
    def market(self):
        if (self.exchange in ("NSE", "BSE")) != (self.currency == "INR"):
            raise ValueError("Currency does not match the exchange")
        return self

    def key(self):
        return self.symbol, self.exchange, self.currency


class Listing(Identity):
    confirmed: Literal[True]
    automatic: bool
    units: Units


class Confirmation(Listing):
    revision: str


class Tick(Identity):
    unit_price: Price
    observed_at: AwareDatetime


class Refresh(BaseModel, extra="forbid"):
    revision: str
    unit_price: Price | None = None
    observed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def complete(self):
        if (self.unit_price is None) != (self.observed_at is None):
            raise ValueError("Supply both price and time")
        return self


class Quote(BaseModel):
    revision: str
    listing: Listing | None
    imported_units: str | None
    state: Literal["fresh", "stale", "unavailable", "manual"]
    offline: bool = False
    source: str | None = None
    observed_at: AwareDatetime | None = None
    age_seconds: int | None = None
    unit_price: str | None = None
    native_value: str | None = None
    value_paise: int | None = None


class Changes(BaseModel):
    updated: int


def read_feed():
    """A local operator supplies at most one observation per exact public listing."""
    path = os.environ.get("FINLIFE_QUOTES_FILE")
    if not path:
        return {}
    try:
        with open(path, "rb") as stream:
            data = stream.read(1_000_001)
        if len(data) > 1_000_000:
            return {}
        rows = json.loads(data)
        if not isinstance(rows, list) or len(rows) > 5000:
            return {}
        feed = {}
        for row in rows:
            tick = Tick.model_validate(row)
            feed[tick.key()] = None if tick.key() in feed else tick
        return feed
    except (OSError, ValueError, RecursionError):
        return {}


def state(db, actor, iid, now):
    item = owned_instrument(db, actor, iid)
    if item["archived"] or item["category"] != "investment" or item["kind"] not in ("Stock", "REIT"):
        raise HTTPException(422)
    day = datetime.fromtimestamp(now, UTC).date().isoformat()
    snapshot = db.exec_driver_sql(
        "SELECT observed_on,units FROM holding_snapshot WHERE instrument_id=? ORDER BY observed_on DESC LIMIT 1",
        (iid,)).first()
    snapshot_day, units = snapshot or (None, None)
    valuation = db.exec_driver_sql(
        "SELECT id,observed_on FROM valuation WHERE instrument_id=? AND observed_on<=? "
        "ORDER BY observed_on DESC,id DESC LIMIT 1", (iid,day)).first()
    vid, valued_on = valuation or (None,None)
    binding = db.exec_driver_sql("SELECT * FROM listing_binding WHERE instrument_id=?", (iid,)).mappings().first()
    token = binding["binding"] if binding else None
    revision = hashlib.sha256(json.dumps([iid,item["revision"],snapshot_day,vid,token,binding["terms"] if binding else None]).encode()).hexdigest()
    view = Quote(revision=revision, listing=None, imported_units=units, state="unavailable")
    if binding:
        view.listing = Listing.model_validate_json(binding["terms"])
        view.offline = bool(binding["offline"])
        last = db.exec_driver_sql(
            "SELECT observed,details FROM quote_observation WHERE instrument_id=? AND binding=? "
            "ORDER BY observed DESC LIMIT 1", (iid,token)).first()
        if last:
            details = json.loads(last.details)
            details.pop("listing")
            view = view.model_copy(update=details)
            view.observed_at = datetime.fromtimestamp(last.observed, UTC)
            view.age_seconds = max(0, now-last.observed)
            view.state = "stale" if view.age_seconds > MAX_AGE else "fresh"
        if binding["valuation_id"] != vid or binding["snapshot_day"] != snapshot_day:
            view.state = "manual"
    return view, token, vid, valued_on, snapshot_day


def publish(db, iid, current, tick, now, key=None, body=None):
    view, token, _, valued_on, _ = current
    manual = body and body.unit_price is not None
    if not tick:
        db.exec_driver_sql("UPDATE listing_binding SET offline=true WHERE instrument_id=?", (iid,))
        return
    observed = int(tick.observed_at.timestamp())
    day = datetime.fromtimestamp(observed, UTC).date().isoformat()
    price = Decimal(tick.unit_price)
    previous = int(view.observed_at.timestamp()) if view.observed_at else None
    if (price <= 0 or observed > now or now-observed > MAX_AGE or (valued_on and day < valued_on)
            or (previous is not None and (observed < previous or
                (observed == previous and price != Decimal(view.unit_price))))):
        raise HTTPException(422)
    if observed == previous:
        db.exec_driver_sql("UPDATE listing_binding SET offline=false WHERE instrument_id=?", (iid,))
        return
    with localcontext() as ctx:
        ctx.prec = 50
        total = (Decimal(view.listing.units)*price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if total <= 0 or total > 10**13:
        raise HTTPException(422)
    amount = int(total*100) if tick.currency == "INR" else None
    details = dict(source="Manual price" if manual else "Local feed", unit_price=tick.unit_price,
                   native_value=str(total), value_paise=amount)
    vid = db.exec_driver_sql(
        "INSERT INTO valuation (instrument_id,observed_on,amount_paise) VALUES (?,?,?) RETURNING id",
        (iid,day,amount)).scalar_one()
    db.exec_driver_sql(
        "INSERT INTO quote_observation (instrument_id,binding,observed,details,request_key,payload) VALUES (?,?,?,?,?,?)",
        (iid,token,observed,json.dumps({**details,"listing":view.listing.model_dump()}),key,
         body.model_dump_json() if body else None))
    db.exec_driver_sql("UPDATE listing_binding SET valuation_id=?,offline=false WHERE instrument_id=?", (vid,iid))


def pricing_router(engine, identity, clock, origin):
    router = APIRouter(prefix="/api/v1", tags=["Pricing"])
    writer = mutation_identity(identity, origin)

    @router.get("/instruments/{instrument_id}/quotes/latest",response_model=Quote)
    def latest(instrument_id: str, user=Depends(identity)):
        with engine.connect() as db:
            begin_snapshot(db)
            return state(db,user["id"],instrument_id,int(clock()))[0]

    @router.put("/instruments/{instrument_id}/listing",response_model=Quote)
    def confirm_listing(instrument_id: str, body: Confirmation, user=Depends(writer)):
        actor, now = user["id"], int(clock())
        with locked_write(engine) as db:
            view, existing, vid, _, snapshot = state(db,actor,instrument_id,now)
            if body.revision != view.revision:
                raise HTTPException(409)
            if Decimal(body.units) <= 0 or (snapshot and Decimal(body.units) != Decimal(view.imported_units)):
                raise HTTPException(422)
            if (view.listing and view.listing.key() == body.key() and view.listing.units == body.units
                    and view.state != "manual"):
                binding = existing
            else:
                binding = uuid4().hex
            terms = body.model_dump_json(exclude={"revision"})
            db.exec_driver_sql(
                "INSERT INTO listing_binding (instrument_id,binding,terms,valuation_id,snapshot_day) VALUES (?,?,?,?,?) "
                "ON CONFLICT(instrument_id) DO UPDATE SET binding=excluded.binding,terms=excluded.terms,"
                "valuation_id=excluded.valuation_id,snapshot_day=excluded.snapshot_day,offline=false",
                (instrument_id,binding,terms,vid,snapshot))
            return state(db,actor,instrument_id,now)[0]

    @router.post("/instruments/{instrument_id}/quotes",response_model=Quote)
    def refresh_quote(instrument_id: str, body: Refresh, user=Depends(writer),
                      key: str = Header(alias="Idempotency-Key", min_length=1,max_length=80)):
        actor, now = user["id"], int(clock())
        feed = {} if body.unit_price else read_feed()
        with locked_write(engine) as db:
            current = state(db,actor,instrument_id,now)
            view = current[0]
            prior = db.exec_driver_sql(
                "SELECT payload FROM quote_observation WHERE instrument_id=? AND request_key=?",
                (instrument_id,key)).first()
            if prior:
                if prior.payload != body.model_dump_json():
                    raise HTTPException(409)
                return view
            if view.revision != body.revision or not view.listing or view.state == "manual":
                raise HTTPException(409)
            listing = view.listing
            tick = Tick(symbol=listing.symbol,exchange=listing.exchange,currency=listing.currency,
                        unit_price=body.unit_price,observed_at=body.observed_at) if body.unit_price else feed.get(listing.key())
            publish(db,instrument_id,current,tick,now,key,body)
            return state(db,actor,instrument_id,now)[0]

    @router.post("/quotes/refresh",response_model=Changes)
    def refresh_automatic(user=Depends(writer)):
        """Poll opted-in listings only. Feed I/O occurs before the write lock."""
        feed = read_feed()
        updated = 0
        with locked_write(engine) as db:
            rows = db.exec_driver_sql(
                "SELECT i.id,b.terms FROM listing_binding b JOIN instrument i ON i.id=b.instrument_id "
                "WHERE i.owner_id=? AND NOT i.archived AND i.category='investment' AND i.kind IN ('Stock','REIT')",
                (user["id"],)).all()
            now = int(clock())
            for iid, terms in rows:
                listing = Listing.model_validate_json(terms)
                if not listing.automatic:
                    continue
                current = state(db,user["id"],iid,now)
                view = current[0]
                if view.state == "manual":
                    continue
                try:
                    publish(db,iid,current,feed.get(listing.key()),now)
                except HTTPException:
                    db.exec_driver_sql("UPDATE listing_binding SET offline=true WHERE instrument_id=?", (iid,))
                after = state(db,user["id"],iid,now)[0]
                if view != after:
                    updated += 1
        return Changes(updated=updated)

    return router
