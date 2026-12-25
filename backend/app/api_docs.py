"""Describe the M1 wire contract for the locally bundled Swagger UI 4."""
from copy import deepcopy


def _oas30(node):
    """Translate the JSON Schema 2020-12 constructs used by our Pydantic models."""
    if isinstance(node, list):
        for child in node:
            _oas30(child)
    elif isinstance(node, dict):
        for child in node.values():
            _oas30(child)
        if node.get("type") == "null" and len(node) > 1:
            node.update(type="object", nullable=True, enum=[None])
        if "const" in node:
            node["enum"] = [node.pop("const")]
        for bound in ("minimum", "maximum"):
            key = "exclusive" + bound.title()
            if type(node.get(key)) in (float, int):
                node[bound], node[key] = node[key], True
        choices = node.get("anyOf", [])
        if {"type": "null"} in choices:
            choices.remove({"type": "null"})
            if len(choices) == 1 and "type" in choices[0]:
                node.pop("anyOf")
                node.update(choices[0], nullable=True)
                if "enum" in node and None not in node["enum"]:
                    node["enum"].append(None)
            else:
                # A nullable sibling of a reference is ignored in OpenAPI 3.0.
                choices.append({"type": "object", "nullable": True, "enum": [None]})


def _strings(*fields):
    return {"type": "object", "required": list(fields),
            "properties": {name: {"type": "string"} for name in fields}}


def install_docs(app, cookie, errors):
    generate = app.openapi
    session = _strings("id", "username", "csrf_token")
    activity = _strings("request_id", "operation", "status")
    activity["properties"]["status"] = {"type": "integer"}
    foundation = {
        "/api/v1/health": _strings("status"),
        "/api/v1/auth/session": session,
        "/api/v1/me": session,
        "/api/v1/me/activity": {"type": "array", "items": activity},
        "/api/v1/synthetic/{owner_id}": _strings("label"),
    }

    def schema():
        if app.openapi_schema is not None:
            return app.openapi_schema
        spec = deepcopy(generate())
        _oas30(spec)
        components = spec["components"]
        components["schemas"]["ApiError"] = _strings("code", "message", "request_id")
        components["securitySchemes"] = {"Session": {
            "type": "apiKey", "in": "cookie", "name": cookie,
            "description": "Sign in on this origin. The browser sends the HttpOnly cookie automatically.",
        }}
        shapes = _m1_responses()
        for path, methods in spec["paths"].items():
            for method, op in methods.items():
                login = path == "/api/v1/auth/session" and method == "post"
                public = login or path == "/api/v1/health"
                op["security"] = [] if public else [{"Session": []}]
                responses = op["responses"]
                if path in foundation and "200" in responses:
                    responses["200"]["content"]["application/json"]["schema"] = foundation[path]
                shape = shapes.get(method + " " + path.removeprefix("/api/v1/"))
                if shape:
                    success = responses.get("200") or responses["201"]
                    success["content"]["application/json"]["schema"] = shape
                codes = {503}
                if not public or login:
                    codes.add(401)
                if login:
                    codes.update([403, 429])
                if "422" in responses:
                    codes.add(422)
                for param in op.get("parameters", []):
                    if param["name"] == "X-CSRF-Token":
                        codes.add(403)
                        param["required"] = True
                        param["schema"].pop("default", None)
                        param["description"] = "Use csrf_token from GET /api/v1/me for this session."
                for code in codes:
                    responses[str(code)] = {"description": errors[code], "content": {
                        "application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}}
                for response in responses.values():
                    response.setdefault("headers", {})["X-Request-ID"] = {
                        "description": "Diagnostic reference", "schema": {"type": "string"}}
        app.openapi_schema = spec
        return spec

    app.openapi = schema


def _m1_responses():
    """Top-level response fields. Nested financial records may vary by scope and consent."""
    def obj(**fields):
        return {"type": "object", "required": list(fields), "properties": fields}

    def many(item):
        return {"type": "array", "items": item}

    text = {"type": "string"}
    count = {"type": "integer"}
    amount = {"type": "integer", "nullable": True, "description": "Paise, null if unknown"}
    record = {"type": "object"}
    rows = many(record)
    date = {"type": "string", "format": "date"}
    event = obj(id=text, label=text, status=text, remaining_paise=amount, settlements=rows)
    settlement = obj(id=text, settled_on=date, amount_paise=count)
    allocation = obj(bill_id=text, remaining_paise=amount, covered_paise=count, assignments=rows)
    forecast = obj(as_of=date, horizon_days=count, starting_cash_paise=amount, series=rows,
                   missing_inputs=rows, first_gap={"type": "object", "nullable": True})
    revision = obj(status=text, terms=record)
    rule = {"$ref": "#/components/schemas/Rule"}
    plan = "families/{family_id}/planning"
    return {
        "get dashboard": obj(scope=text, currency=text, as_of=date, current=record, history=rows,
                             monthly_cash_flow=rows, map_records=rows, components=rows, recurring=rows, forecast=forecast, items=rows, recent=rows),
        "get families/{family_id}/dashboard": obj(scope=text, family=record, branches=rows, positions=rows,
                                                 current=record, history=rows, bills=rows,
                                                 goals=rows, projection=rows, reminders=rows),
        "post me/exports": obj(id=text, expires_at=count),
        "get me/exports/{export_id}": obj(scope=text, currency=text),
        "get me/deletion-request": obj(status=text),
        "put me/deletion-request": obj(status=text, requested_at=count),
        "get " + plan: obj(family_id=text, members=rows, records=rows, joint_totals=record),
        "post " + plan + "/records": obj(id=text, label=text),
        "patch " + plan + "/records/{record_id}": obj(id=text, label=text),
        "get " + plan + "/records/{record_id}/history": many(obj(details=record)),
        "get inventory/events": many(event),
        "get occurrences": many(event),
        "post instruments/{instrument_id}/events": event,
        "patch inventory/events/{event_id}": event,
        "post inventory/events/{event_id}/settlements": settlement,
        "post occurrences/{event_id}/settlements": settlement,
        "post assets/{asset_id}/expenses": obj(id=text),
        "post assistant/subscriptions": obj(id=text),
        "get inventory/summary": obj(components=rows, as_of=date, assets_paise=count, liabilities_paise=count,
                                     net_worth_paise=count, missing_assets=count, missing_liabilities=count),
        "post inventory/funding-preview": obj(bill_id=text, remaining_paise=amount),
        "get commitments": many(obj(id=text)),
        "post commitments": obj(id=text),
        "post commitments/materialize": obj(created=count, through=date),
        "get reminders": many(obj(id=text, label=text, due_on=date, remaining_paise=amount)),
        "get income-allocations": many(allocation),
        "put occurrences/{bill_id}/allocations": allocation,
        "get forecast": forecast,
        "get calculation-rules": many(rule),
        "post calculation-rules": rule,
        "post calculation-rules/accrual": obj(interest_paise=amount, segments=rows),
        "post loan-rates/preview": obj(status=text, annual_percent=text,
                                      repayment={"type": "object", "nullable": True}),
        "get instruments/{instrument_id}/loan-revisions": many(revision),
        "post instruments/{instrument_id}/loan-revisions": revision,
        "post loan-plans": {"oneOf": [obj(schedule=rows, repayment=record), obj(instrument_id=text)]},
    }
