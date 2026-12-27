import hashlib,json,random,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/".claude/skills/api-pagination-evidence-audit/scripts/audit.py"
def p(req=None,nxt=None,ids=(),ctx="scope",count=None,total=None):
    return dict(capture_context=ctx,request_cursor=req,next_cursor=nxt,reported_count=count,reported_total=total,item_ids=list(ids))
def m(*pages,start=None,total=None,ctx="scope"):
    return dict(schema="api-pagination-evidence-v1",capture_context=ctx,start_cursor=start,declared_total=total,pages=list(pages))
class CLI(unittest.TestCase):
    def path(self,path,code):
        result=subprocess.run([sys.executable,str(SCRIPT),str(path)],capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,code,result.stdout+result.stderr)
        self.assertEqual(result.stderr,"")
        report=json.loads(result.stdout)
        self.assertEqual(report["status"],{0:"PASS",1:"FAIL",2:"INVALID",3:"REVIEW"}[code])
        return report,result.stdout
    def raw(self,data,code):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"manifest.json";path.write_bytes(data)
            before=hashlib.sha256(data).digest()
            report,_=self.path(path,code)
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(),before)
            return report
    def doc(self,data,code):return self.raw(json.dumps(data).encode(),code)
    def test_clean_fixture(self):
        r,raw=self.path(ROOT/"examples/clean.json",0)
        self.assertEqual(r["page_records"],3)
        self.assertEqual(r["unique_item_ids"],3)
        self.assertTrue(r["complete_initial_to_terminal_chain"])
        self.assertNotIn("cursor-a",raw)
    def test_conflicts_fixture(self):
        r,raw=self.path(ROOT/"examples/conflicts.json",1)
        self.assertEqual(r["findings_by_code"],{"request_cursor_mismatch":1,"reported_total_mismatch":1,
            "reported_page_count_mismatch":1,"duplicate_item_id":1,"capture_context_mismatch":1,
            "page_after_terminal":1,"reused_request_cursor":1,"inconsistent_page_totals":1})
        self.assertFalse(r["complete_initial_to_terminal_chain"])
        self.assertNotIn("other-context",raw)
        self.assertNotIn("item-b",raw)
    def test_repeat_exact_output(self):
        path=ROOT/"examples/conflicts.json"
        self.assertEqual(self.path(path,1)[1],self.path(path,1)[1])
    def test_empty_terminal(self):
        self.doc(m(p(),total=0),0)
    def test_single_terminal_with_item(self):
        self.doc(m(p(ids=["one"]),total=1),0)
    def test_empty_advancing_pages(self):
        self.doc(m(p(nxt="a"),p(req="a",nxt="b"),p(req="b",ids=["one"]),total=1),0)
    def test_no_total_review(self):
        r=self.doc(m(p(ids=["one"])),3)
        self.assertEqual(r["review_reasons"],["no_consistent_declared_total"])
    def test_page_total_fallback(self):
        r=self.doc(m(p(ids=["one"],total=1)),0)
        self.assertEqual(r["declared_total_source"],"reported_pages")
    def test_manifest_total_no_page_metadata(self):
        r=self.doc(m(p(ids=["one"]),total=1),0)
        self.assertEqual(r["reported_page_count_declarations"],0)
        self.assertEqual(r["reported_total_declarations"],0)
    def test_inconsistent_page_total_no_manifest(self):
        r=self.doc(m(p(nxt="a",total=1),p(req="a",total=2)),1)
        self.assertEqual(r["findings_by_code"],{"inconsistent_page_totals":1})
        self.assertIsNone(r["declared_total"])
    def test_manifest_page_total_mismatch(self):
        self.assertEqual(self.doc(m(p(total=1),total=0),1)["findings_by_code"],{"reported_total_mismatch":1})
    def test_page_count_mismatch(self):
        r=self.doc(m(p(ids=["one"],count=2),total=1),1)
        self.assertEqual(r["findings_by_code"],{"reported_page_count_mismatch":1})
    def test_missing_terminal(self):
        r=self.doc(m(p(nxt="a",ids=["one"]),total=2),3)
        self.assertEqual(r["review_reasons"],["missing_terminal_page"])
    def test_missing_terminal_equal_count_still_review(self):
        self.doc(m(p(nxt="a",ids=["one"]),total=1),3)
    def test_partial_start_terminal(self):
        r=self.doc(m(p(req="a",ids=["one"]),start="a",total=2),3)
        self.assertEqual(r["review_reasons"],["noninitial_start_cursor"])
    def test_partial_exceeds_total(self):
        r=self.doc(m(p(req="a",ids=["one","two"]),start="a",total=1),1)
        self.assertEqual(r["findings_by_code"],{"unique_count_exceeds_declared_total":1})
    def test_complete_low_total(self):
        self.assertEqual(self.doc(m(p(ids=["one"]),total=2),1)["findings_by_code"],{"complete_chain_total_mismatch":1})
    def test_complete_high_total(self):
        self.assertEqual(self.doc(m(p(ids=["one","two"]),total=1),1)["findings_by_code"],{"unique_count_exceeds_declared_total":1})
    def test_duplicate_within_page(self):
        r=self.doc(m(p(ids=["one","one"]),total=1),1)
        self.assertEqual(r["findings_by_code"],{"duplicate_item_id":1})
        self.assertEqual(r["findings"][0]["first_item_index"],1)
    def test_duplicate_across_pages(self):
        r=self.doc(m(p(nxt="a",ids=["one"]),p(req="a",ids=["one"]),total=1),1)
        self.assertEqual(r["findings_by_code"],{"duplicate_item_id":1})
        self.assertEqual(r["findings"][0]["first_page_index"],1)
    def test_case_and_leading_zero_exact(self):
        self.doc(m(p(ids=["a","A","01","1"]),total=4),0)
    def test_whitespace_significant(self):
        self.doc(m(p(ids=["one","one "]),total=2),0)
    def test_initial_mismatch(self):
        r=self.doc(m(p(req="a"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"request_cursor_mismatch":1})
    def test_chain_break(self):
        r=self.doc(m(p(nxt="a"),p(req="b"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"request_cursor_mismatch":1})
    def test_self_loop(self):
        r=self.doc(m(p(nxt="a"),p(req="a",nxt="a"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"cursor_cycle":1})
    def test_longer_cycle(self):
        r=self.doc(m(p(nxt="a"),p(req="a",nxt="b"),p(req="b",nxt="a"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"cursor_cycle":1})
    def test_request_reused(self):
        r=self.doc(m(p(nxt="a"),p(req="a",nxt="b"),p(req="a"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"request_cursor_mismatch":1,"reused_request_cursor":1})
    def test_pages_after_terminal(self):
        r=self.doc(m(p(),p(req="a"),total=0),1)
        self.assertEqual(r["findings_by_code"],{"page_after_terminal":1})
    def test_second_initial_after_terminal(self):
        r=self.doc(m(p(),p(),total=0),1)
        self.assertEqual(r["findings_by_code"],{"page_after_terminal":1,"reused_request_cursor":1})
    def test_context_mismatch_disables_total_gate(self):
        r=self.doc(m(p(ids=["one","two"],ctx="different"),total=1),1)
        self.assertEqual(r["findings_by_code"],{"capture_context_mismatch":1})
        self.assertFalse(r["context_consistent"])
    def test_findings_truncated(self):
        r=self.doc(m(p(ids=["same"]*151),total=1),1)
        self.assertEqual(r["findings_total"],150)
        self.assertEqual(len(r["findings"]),100)
        self.assertTrue(r["findings_truncated"])
    def test_empty_pages_invalid(self):self.doc(m(total=0),2)
    def test_empty_cursor_invalid(self):self.doc(m(p(nxt=""),total=0),2)
    def test_blank_id_invalid(self):self.doc(m(p(ids=[" "]),total=1),2)
    def test_numeric_id_invalid(self):self.doc(m(p(ids=[1]),total=1),2)
    def test_negative_total_invalid(self):self.doc(m(p(),total=-1),2)
    def test_boolean_count_invalid(self):self.doc(m(p(count=True),total=0),2)
    def test_float_total_invalid(self):self.doc(m(p(),total=0.0),2)
    def test_extra_credentials_field_rejected(self):
        row=p();row["authorization"]="dummy"
        self.doc(m(row,total=0),2)
    def test_invalid_json_duplicate_keys(self):self.raw(b'{"schema":"x","schema":"y"}',2)
    def test_nonfinite_json(self):self.raw(b'{"schema":NaN}',2)
    def test_too_large(self):self.raw(b" "*2000001,2)
    def test_invalid_utf8(self):self.raw(b"\xff",2)
    def test_directory(self):
        with tempfile.TemporaryDirectory() as tmp:self.path(Path(tmp),2)
    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            _,raw=self.path(Path(tmp)/"missing",2)
            self.assertNotIn(tmp,raw)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            link=Path(tmp)/"link"
            try:link.symlink_to(ROOT/"examples/clean.json")
            except OSError:self.skipTest("symlink unavailable")
            self.path(link,2)
    def test_seeded_split_and_duplicate_oracle(self):
        # Independently construct complete random ordered partitions of unique
        # identities, then inject exactly one duplicate and count via a set.
        rng=random.Random(2026)
        for case in range(10):
            ids=[f"i{i:03d}" for i in range(rng.randrange(2,70))]
            rng.shuffle(ids)
            pages=[];index=0
            while index<len(ids):
                end=min(index+rng.randrange(1,8),len(ids))
                req=None if not pages else f"c{len(pages)}"
                nxt=None if end==len(ids) else f"c{len(pages)+1}"
                pages.append(p(req,nxt,ids[index:end],count=end-index))
                index=end
            report=self.doc(m(*pages,total=len(ids)),0)
            self.assertEqual(report["unique_item_ids"],len(set(ids)))
            pages[-1]["item_ids"].append(ids[0]);pages[-1]["reported_count"]+=1
            report=self.doc(m(*pages,total=len(ids)),1)
            self.assertEqual(report["findings_by_code"],{"duplicate_item_id":1})
            self.assertEqual(report["unique_item_ids"],len(set(ids)))
if __name__=="__main__":unittest.main()
