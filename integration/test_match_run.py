"""Synthetic DART handoff, no credentials, database, archived runs or network."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch

import match_run as flow
from run_pipeline33 import validate_options
from composition import weights
from integration_check import check_recovered


class MatchRun(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name)
        xml = '<TITLE ATOC="Y">1. 사업의 개요</TITLE><P>제품을 판매한다.</P>'.encode()
        self.code = "000001"
        receipt = "20261111000001"
        self.xml = self.dest / self.code / (receipt + ".xml")
        self.xml.parent.mkdir()
        self.xml.write_bytes(xml)
        self.x = dict(code=self.code, receipt=receipt, filing_sha=sha256(xml).hexdigest(),
                      total=100, currency="KRW", company="가상기업", level="PRODUCT",
                      product_checked=True, final_table="T1", product_gap=0,
                      projection=[[["제품A", 95, "R1C1", "", ""], ["기타", 5, "R2C1", "", ""]], "원", ""])
        cohort = dict(period="CFY2026dTQA", source="DART XML", cohort=[dict(code=self.code, receipt=receipt)])
        flow.save(self.dest, "cohort", cohort)
        config = flow.save(self.dest, "config", dict(cohort=cohort))
        self.src = flow.save(config.with_suffix(""), self.code, self.x)
        flow.save(config.with_suffix(""), "frozen", dict(settings=config.name, results=[self.x]))

    def test_direct_handoff(self):
        theme = next(n for n in flow.matcher.THEMES if n != "기타")
        response = dict(status="completed", usage=dict(input_tokens=5, output_tokens=3),
            output=json.dumps(dict(segments=[dict(segment_id=self.code + "-0", theme=theme, step=1,
                                                   evidence=1, reason="공시", sub_themes=[]),
                dict(segment_id=self.code+"-1", theme="기타", evidence=0, reason="기타", sub_themes=[])])))
        with (patch("dart_section_mcp.DART_XML", self.dest),
              patch("socket.create_connection", side_effect=AssertionError),
              patch.object(flow.trial, "pipeline_api_key", return_value="fake"),
              patch("extraction_llm.extraction_model"),
              patch("extraction_llm.decide", return_value=response) as model):
            flow.run(self.dest, False)
            model.assert_not_called()
            self.assertFalse((self.dest / "themes").exists())
            manifest = flow.run(self.dest, True)
            model.assert_called_once()
            batch = flow.read(manifest)
            result = flow.read(manifest.parent / batch["files"][0])
            self.assertEqual([m["theme"] for m in result["mappings"]], [theme, "기타"])
            self.assertEqual(result["mappings"][0]["ref"], "T1:R1C1")
            self.assertEqual(flow.read(self.src), self.x)
            self.xml.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                flow.run(self.dest, True)
            model.assert_called_once()

    def test_finance_bypasses_regular_extraction(self):
        row = dict(self.x, route="finance", finance_basis="single", scope="연결",
                   period="CFY2026dTQA", source_cell="T5:R1C2", total_source=None, total=None, parents=[])
        dest = self.dest/"finance_run"
        source = flow.save(dest,"finance",[row])
        cohort = dict(flow.one(self.dest,"cohort"),finance_source=source.name,
                      finance_codes=[self.code],cohort=[])
        flow.save(dest,"cohort",cohort)
        cfg=flow.save(dest,"config",dict(cohort=cohort))
        flow.save(cfg.with_suffix(""),"frozen",dict(settings=cfg.name,results=[]))
        with patch("dart_section_mcp.DART_XML",self.dest):
            _,jobs=flow.prepare(dest)
        company,parts=jobs[0]
        item,=company["items"]
        self.assertEqual((item["kind"],item["weight"],item["segment_revenue"]),("finance_single",1,None))
        prompts=[]
        flow.matcher.match_frozen(company,parts,lambda p:prompts.append(p) or {"segments":[]},dry=True)
        self.assertIn("대표 테마",prompts[0])
        self.assertNotIn("매출 0원",prompts[0])

    def test_v3_amounts_and_missing_only(self):
        self.assertEqual(len(flow.matcher.THEMES), 31)
        self.assertTrue(all(t["definition"] and t["boundary"] for t in flow.matcher.THEMES.values()))
        rows = [dict(segment_id=k, segment_name=k, segment_revenue=v, weight=v/1000,
                     kind="product") for k,v in [("a",980),("b",10),("c",5)]]
        rows.append(dict(segment_id="d", segment_name="미분류 잔여", segment_revenue=None,
                         weight=.005, kind="unallocated"))
        prompts = []
        def ask(prompt):
            prompts.append(prompt)
            first = dict(segment_id="a", theme="은행", step=1, reason="예금", evidence=1)
            if len(prompts) == 1:
                return dict(segments=[first])
            return dict(segments=[dict(first,theme="증권"),dict(first,segment_id="b",theme="보험")])
        result = flow.matcher.match_frozen(dict(self.x,items=rows), {"절":"예금과 보험"}, ask)
        self.assertEqual(len(prompts), 2)
        self.assertIn("매출 980원", prompts[0])
        self.assertIn("segment_id=b", prompts[1])
        self.assertNotIn("segment_id=a", prompts[1])
        self.assertNotIn("segment_id=c", prompts[0])
        self.assertEqual([r["theme"] for r in result], ["은행","보험","기타","기타"])
        self.assertEqual(result[-1]["relation"], "unknown")

    def test_graph_through_stage3(self):
        import batch33_detail as detail
        import stage3
        dest = self.dest / "run"
        table = "<TABLE><TR><TD>가전사업부</TD><TD>100</TD></TR></TABLE>"
        xml = '<TITLE ATOC="Y">1. 사업의 개요</TITLE><P>가전을 판매한다.</P><P>(단위 : 원)</P>' + table
        self.xml.write_bytes(xml.encode())
        row = dict(company="가상기업", code=self.code, receipt=self.x["receipt"], scope="연결", total=100,
                   filing_sha=sha256(xml.encode()).hexdigest(), checked=False, raw=table, table="T1",
                   route="stage1", next_step="detail", status="kept", discontinued={}, calls=[])
        packet = dict(payload=dict(overview="가전", amount_options=[]), tags=dict(detail_checks=[]),
                      revenue=dict(row, currency="KRW"))
        flow.save(dest, "cohort", dict(period="CFY2026dTQA", source="DART XML", revenue_route="v4",
                  cohort=[dict(code=self.code, receipt=row["receipt"])]))
        flow.save(dest, "reviewed", dict(results=[row]))
        flow.save(dest, "packets", [packet])
        def ask(prompt, payload, schema):
            if prompt == detail.PROMPT:
                return dict(level="SEGMENT")
            self.assertEqual(prompt, detail.PARENT)
            return dict(items=[dict(label="R1C1", value="R1C2", adjustment=False)])
        with (patch.object(detail, "folder", return_value=dest),
              patch("detail_pilot.ROOT", self.dest), patch("dart_section_mcp.DART_XML", self.dest),
              patch("batch33_detail.check_identity"), patch.object(detail, "bind_calls", return_value=(ask, None))):
            detail.main()
            stage3.run(dest, self.code)
            meta, jobs = flow.prepare(dest)
            self.assertEqual(jobs[0][0]["items"][0]["segment_name"], "가전사업부")
            self.assertEqual(jobs[0][0]["items"][0]["weight"], 1)
            self.assertIn("가전을 판매한다", jobs[0][1]["사업의 개요"])
            # A synthetic file outside the DART and frozen result inputs cannot influence extraction.
            unrelated = dest / "ignored.json"
            for data in ("{}", "[]"):
                unrelated.write_text(data)
                detail.main()
                self.assertEqual(flow.prepare(dest), (meta, jobs))

    def test_composition(self):
        parts = [dict(name="가전", krw=100, adjustment=False, unit="원", table="T1", value="R1C2")]
        x = dict(self.x, parents=parts, scope="연결", level="SEGMENT", checked=True, product_checked=False)
        r = check_recovered(x, parts)
        r.update(composition=weights(r, []), receipt=x["receipt"], filing_sha=x["filing_sha"], source=self.src.name)
        flow.save(self.dest / "composition" / self.code, "frozen", r)
        result = flow.convert(self.dest, self.src, x)
        self.assertEqual([i["segment_name"] for i in result["items"]], ["가전"])
        r["composition"]["groups"][0]["parts"] = [
            dict(label="기기", amount=90, weight=.9, kind="specific", ref="T2:R1C2"),
            dict(label="미분류 잔여", amount=None, weight=.1, kind="unallocated", ref="")]
        rows = list(flow.composition_rows(x, r))
        self.assertEqual([t[0] for t in rows], ["가전 / 기기", "가전 / 미분류 잔여"])
        x.update(level="REVIEW")
        recovered = [dict(parts[0], kind="사업부")]
        record = dict(flow.finish(x, recovered, "기존 검산 복원"), code=x["code"], receipt=x["receipt"],
                      currency="KRW", total=100, filing_sha=x["filing_sha"])
        flow.save(self.dest / "recovery3" / self.code, "result", record)
        self.assertEqual(flow.convert(self.dest, self.src, x)["items"], result["items"])

    def test_invalid_product_total(self):
        self.x["total"] = 120
        with self.assertRaises(ValueError):
            flow.convert(self.dest, self.src, self.x)

    def test_negative_parent_is_held(self):
        import stage3
        dest = self.dest / "negative"
        cfg = flow.save(dest, "config", dict(cohort=dict(period="CFY2026dTQA")))
        parts = [dict(name=name, krw=value, unit="원", adjustment=False, table="T1", value=cell)
                 for name, value, cell in [("가전", 110, "R1C1"), ("기계", -10, "R2C1")]]
        x = dict(self.x, level="SEGMENT", scope="연결", parents=parts, checked=True, product_checked=False)
        source = flow.save(cfg.with_suffix(""), self.code, x)
        evidence = dict(rows={}, parents={"S1": dict(name="가전", source=110),
                                          "S2": dict(name="기계", source=-10)}, bridge=None)
        with patch.object(stage3, "evidence", return_value=evidence):
            held = flow.read(stage3.run(dest, self.code))
        self.assertEqual(held["groups"][1]["final"], -10)
        result = flow.convert(dest, source, x)
        self.assertEqual(result["items"], [])
        self.assertEqual(result["review"], held["reason"])

    def test_skip_residual_and_missing_answer(self):
        company = dict(self.x, items=[dict(segment_id=str(i), segment_name="부품", kind=kind,
                            weight=w, segment_revenue=1) for i, (kind, w) in enumerate(
                                [("parent", .005), ("unallocated", .1), ("specific", .895)])])
        result = flow.matcher.match_frozen(company, {"절": "공시"}, lambda p: {"segments": []})
        self.assertEqual([i["status"] for i in result], ["fixed", "unallocated", "unknown"])
        self.assertEqual(result[2]["theme"], "기타")

    def test_keep_main_theme_without_verified_quote(self):
        company = dict(self.x, items=[dict(segment_id="s", segment_name="설비",
                       kind="product", weight=1, segment_revenue=100)])
        for index in (0, 55):
            answer = dict(segment_id="s", theme="기계", evidence=index, reason="설비 매출",
                          sub_themes=[dict(theme="전력", reason="용도", evidence=1)])
            rows = flow.matcher.match_frozen(company, {"절": "설비 매출"}, lambda p: {"segments":[answer]})
            self.assertEqual(rows[0]["theme"], "기계")
            self.assertEqual(rows[0]["relation"], "unknown")
            self.assertIsNone(rows[0]["evidence"])
            self.assertEqual(rows[0]["subs"], [])

    def test_db_output(self):
        db = MagicMock()
        db.execute.return_value.rowcount = 1
        answer = dict(status="completed", usage=dict(input_tokens=15,output_tokens=5),
                      output=json.dumps(dict(segments=[
                          dict(segment_id=self.code+"-"+str(i),theme="기타",reason="공시",evidence=0)
                          for i in range(2)])))
        with (patch("dart_section_mcp.DART_XML",self.dest),
              patch.object(flow.trial,"pipeline_api_key",return_value="fake"),
              patch("extraction_llm.extraction_model"),
              patch("extraction_llm.decide",return_value=answer)):
            run_id = flow.run(self.dest,True,db)
        self.assertFalse((self.dest / "themes").exists())
        calls = db.cursor.return_value.__enter__.return_value.executemany.call_args_list
        rows, tags = [call.args[1] for call in calls]
        self.assertEqual([r[12] for r in rows],[95,5])
        self.assertTrue(all(r[0]==run_id and r[3]=="기타" for r in tags))
        self.assertIn("finished_at=now()",db.execute.call_args.args[0])

    def test_options(self):
        validate_options(["--themes-only","--live","--theme-db"])
        validate_options(["--themes","--live","--etf","--theme-db"])
        with self.assertRaises(SystemExit):
            validate_options(["--themes-only","--theme-db"])
        for args in (["--themes-only"], ["--themes", "--live", "--from30=x"], ["--live", "--themes", "--etf"]):
            validate_options(args)
        for args in (["--themes"], ["--themes-only", "--etf"], ["--themes-only", "--themes", "--live"]):
            with self.assertRaises(SystemExit):
                validate_options(args)

    def test_guard(self):
        with self.assertRaises(PermissionError):
            flow.guard("open", (str(flow.ROOT / "evaluation" / "synthetic.json"), "r", 0))
        flow.guard("open", (str(flow.TAXONOMY), "r", 0))
