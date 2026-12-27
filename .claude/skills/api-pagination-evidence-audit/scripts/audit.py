#!/usr/bin/env python3
"""Audit an explicitly captured cursor pagination chain without contacting an API."""
import argparse
import json
import os
import stat
import sys

MAX_BYTES=2_000_000
MAX_PAGES=5000
MAX_ITEM_IDS=100000
MAX_TOTAL=1_000_000_000

class Invalid(ValueError):
    pass

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise Invalid("duplicate JSON key")
        result[key]=value
    return result

def nonfinite(_):
    raise Invalid("nonfinite JSON constant")

def load(path):
    if os.path.islink(path): raise Invalid("input must be a regular file, not a symlink")
    flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NONBLOCK",0)|getattr(os,"O_NOFOLLOW",0)
    with os.fdopen(os.open(path,flags),"rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode): raise Invalid("input must be a regular file")
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise Invalid("input byte limit exceeded")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=nonfinite)

def shape(obj,keys):
    if type(obj)!=dict or set(obj)!=set(keys.split()): raise Invalid("unsupported or missing fields")

def token(v,nullable=False):
    if nullable and v is None: return None
    if type(v)!=str or not 1<=len(v)<=1000 or not v.strip() or not all(c.isprintable() for c in v):
        raise Invalid("expected nonblank printable opaque string (1–1000 characters)")
    return v

def count(v):
    if v is None: return None
    if type(v)!=int or not 0<=v<=MAX_TOTAL: raise Invalid("expected nonnegative integer count or null")
    return v

def audit(doc):
    shape(doc,"schema capture_context start_cursor declared_total pages")
    if doc["schema"]!="api-pagination-evidence-v1": raise Invalid("unsupported schema")
    context=token(doc["capture_context"])
    initial=token(doc["start_cursor"],nullable=True)
    manifest_total=count(doc["declared_total"])
    pages=doc["pages"]
    if type(pages)!=list or not 1<=len(pages)<=MAX_PAGES: raise Invalid("pages must be a nonempty bounded array")
    findings,counts=[],{}
    item_pos,request_pos={},{}
    totals={}
    items=0
    page_count_declarations=0
    page_total_declarations=0
    expected_cursor=initial
    prior_terminal=False
    chain_valid=True
    context_valid=True
    totals_valid=True
    def issue(code,**fields):
        counts[code]=counts.get(code,0)+1
        if len(findings)<100: findings.append(dict(code=code,**fields))
    for p,row in enumerate(pages,1):
        shape(row,"capture_context request_cursor next_cursor reported_count reported_total item_ids")
        page_context=token(row["capture_context"])
        request=token(row["request_cursor"],nullable=True)
        following=token(row["next_cursor"],nullable=True)
        page_count=count(row["reported_count"])
        page_total=count(row["reported_total"])
        ids=row["item_ids"]
        if type(ids)!=list or len(ids)>MAX_ITEM_IDS: raise Invalid("item_ids must be a bounded array")
        items+=len(ids)
        if items>MAX_ITEM_IDS: raise Invalid("total item ID limit exceeded")
        if page_context!=context:
            issue("capture_context_mismatch",page_index=p)
            context_valid=False
        if prior_terminal:
            issue("page_after_terminal",page_index=p)
            chain_valid=False
        elif request!=expected_cursor:
            issue("request_cursor_mismatch",page_index=p)
            chain_valid=False
        if request in request_pos:
            issue("reused_request_cursor",page_index=p,first_page_index=request_pos[request])
            chain_valid=False
        else:
            request_pos[request]=p
        if following is not None and following in request_pos:
            issue("cursor_cycle",page_index=p,first_request_page_index=request_pos[following])
            chain_valid=False
        expected_cursor=following
        prior_terminal=prior_terminal or following is None
        if page_count is not None:
            page_count_declarations+=1
            if page_count!=len(ids):
                issue("reported_page_count_mismatch",page_index=p,reported_count=page_count,captured_count=len(ids))
        if page_total is not None:
            page_total_declarations+=1
            if page_total not in totals:
                totals[page_total]=p
            if manifest_total is not None and page_total!=manifest_total:
                issue("reported_total_mismatch",page_index=p)
                totals_valid=False
        for j,value in enumerate(ids,1):
            ident=token(value)
            if ident in item_pos:
                oldp,oldj=item_pos[ident]
                issue("duplicate_item_id",page_index=p,item_index=j,first_page_index=oldp,first_item_index=oldj)
            else: item_pos[ident]=(p,j)
    if len(totals)>1:
        totals_valid=False
        issue("inconsistent_page_totals",distinct_totals=len(totals),
              page_indices=list(totals.values())[:100])
    expected_total=manifest_total
    total_source="manifest" if manifest_total is not None else "none"
    if expected_total is None and len(totals)==1:
        expected_total=next(iter(totals))
        total_source="reported_pages"
    complete=initial is None and expected_cursor is None and chain_valid and context_valid
    if expected_total is not None and totals_valid and context_valid:
        # On a partial chain count equality cannot prove completeness. But
        # distinct captured IDs above the declared global total is a conflict.
        if len(item_pos)>expected_total:
            issue("unique_count_exceeds_declared_total",unique_count=len(item_pos),declared_total=expected_total)
        elif complete and len(item_pos)!=expected_total:
            issue("complete_chain_total_mismatch",unique_count=len(item_pos),declared_total=expected_total)
    review=[]
    if initial is not None: review.append("noninitial_start_cursor")
    if expected_cursor is not None: review.append("missing_terminal_page")
    if expected_total is None: review.append("no_consistent_declared_total")
    if not totals_valid: review.append("conflicting_total_declarations")
    if not context_valid: review.append("inconsistent_capture_context")
    if not chain_valid: review.append("invalid_cursor_chain")
    n=sum(counts.values())
    return {
        "status":"FAIL" if n else ("REVIEW" if review else "PASS"),
        "scope":"supplied normalized cursor evidence only",
        "page_records":len(pages),"item_records":items,"unique_item_ids":len(item_pos),
        "reported_page_count_declarations":page_count_declarations,"reported_total_declarations":page_total_declarations,
        "declared_total":expected_total,"declared_total_source":total_source,
        "complete_initial_to_terminal_chain":complete,"chain_valid":chain_valid,
        "context_consistent":context_valid,"total_declarations_consistent":totals_valid,
        "review_reasons":review,"findings_total":n,"findings_by_code":counts,
        "findings_truncated":n>len(findings),"findings":findings,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",help="caller-selected normalized local JSON")
    args=parser.parse_args()
    try: result=audit(load(args.manifest))
    except (Invalid,OSError,ValueError,RecursionError) as exc:
        print(json.dumps({"status":"INVALID","reason":str(exc) if isinstance(exc,Invalid) else "cannot read or parse input"},sort_keys=True))
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return {"PASS":0,"FAIL":1,"REVIEW":3}[result["status"]]

if __name__=="__main__": sys.exit(main())
