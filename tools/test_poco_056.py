"""Offline checks for the optional 0.20.56 diagnostic paths."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class Diagnostics(unittest.TestCase):
    def test_switches(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            create table process(upid,pid,name);
            create table thread(utid,tid,upid);
            create table thread_track(id,utid);
            create table slice(id,track_id,ts,name);
            create table sched(utid,ts,dur);
            insert into process values (1,20,'com.poiopro.orinative');
            insert into thread values (4,21,1);
            insert into thread_track values (2,4);
            insert into slice values
              (1,2,1000000,'Ori/switch/logic'),
              (2,2,2000000,'Ori/299/frame checks'),
              (3,2,5000000,'Ori/switch/render'),
              (4,2,8000000,'Ori/switch/other');
            insert into sched values (4,0,3000000),(4,4000000,6000000);
        """)
        sql=Path(__file__).with_name("ori_apa.sql").read_text()
        self.assertEqual(db.execute(sql).fetchall(),[
            (20,21,'Ori/switch/logic',1,4,3,4),
            (20,21,'Ori/switch/render',1,3,3,3)])

    def test_merge(self):
        import ori_pgo
        if not (ori_pgo.BIN/"llvm-profdata.exe").exists():
            self.skipTest("requires local Windows NDK")
        with tempfile.TemporaryDirectory() as tmp, patch.object(ori_pgo,"OUT",Path(tmp)):
            out=Path(tmp)/"managed"
            out.mkdir()
            raw=out/"synthetic.profraw"
            raw.write_text(":ir\nori_wide_fixture\n123456\n2\n25\n10\n")
            ori_pgo.merge([raw])
            merged=out/"ori-056.profdata"
            before=merged.read_bytes()
            self.assertTrue(before)
            with self.assertRaises(ValueError):
                ori_pgo.merge([raw,raw])
            raw.write_text(":ir\nori_wide_fixture\n123456\n2\n0\n0\n")
            with self.assertRaises(ValueError):
                ori_pgo.merge([raw])
            self.assertEqual(merged.read_bytes(),before)
