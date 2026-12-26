"""Local sparse term vectors. The provider receives only matched excerpts."""
from collections import Counter
import json
import math
import re

STOP = set("what which when where is was are the for and with how much about does this that please my me tell can you".split())


def terms(text):
    return Counter(word for word in re.findall(r"[^\W_]+", text.casefold()) if len(word) > 2 and word not in STOP)


def vectors(lines):
    return [terms(line) for line in lines]


def search(db, owner, question, instrument_id=None):
    query = terms(question)
    if not query:
        return []
    sql = (
        "SELECT d.id,d.name,d.index_revision,p.page,p.sections,p.vectors "
        "FROM document_passage p JOIN instrument_document d ON d.id=p.document_id "
        "JOIN instrument i ON i.id=d.instrument_id WHERE i.owner_id=? AND NOT i.archived"
    )
    params = (owner,)
    if instrument_id is not None:
        sql += " AND i.id=?"
        params += (instrument_id,)
    candidates = []
    for row in db.exec_driver_sql(sql, params).mappings():
        for line, vector in zip(json.loads(row["sections"]), json.loads(row["vectors"])):
            dot = sum(count * vector.get(term, 0) for term, count in query.items())
            if dot:
                score = dot / math.sqrt(sum(value * value for value in vector.values()))
                candidates.append((score, row["id"], row["page"], line[:1000], row["name"], row["index_revision"]))
    candidates.sort(reverse=True)
    return [
        dict(id=key, page=page, text=line, name=name, revision=revision)
        for _, key, page, line, name, revision in candidates[:6]
    ]
