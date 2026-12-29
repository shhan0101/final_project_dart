import unittest
from batch33_start import FIXED30, sample30
from run_pipeline33 import validate_options


class Offline30(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(code=c, route='stage1') for c in FIXED30]
        self.rows += [dict(code=str(i), route='stage2') for i in range(100)]
        self.rows += [dict(code='x', route='finance'), dict(code='y', route='unavailable')]

    def test_repeatable_draw(self):
        selected, info = sample30(self.rows)
        self.assertEqual((selected, info), sample30(self.rows[::-1]))
        self.assertEqual([r['code'] for r in selected[:3]], list(FIXED30))
        self.assertEqual(len({r['code'] for r in selected}), 30)
        self.assertFalse({'x','y'} & set(info['eligible']))

    def test_no_replacement(self):
        for rows in (self.rows[1:], self.rows[:29], self.rows+self.rows[:1]):
            with self.assertRaises(ValueError):
                sample30(rows)

    def test_offline_only(self):
        validate_options(['--live','--from30=source','--stage3'])
        for args in (['--from30=source'],['--from30=source','--etf','--live']):
            with self.assertRaises(SystemExit):
                validate_options(args)
        validate_options(['--etf','--sample30'])
        for options in (['--sample30'], ['--sample30','--etf','--live'], ['--sample3','--live']):
            with self.assertRaises(SystemExit):
                validate_options(options)

    def test_period_options(self):
        import report_period
        from unittest.mock import patch
        from run_pipeline33 import configure_period
        with patch.object(report_period, 'ACTIVE'):
            for key, suffix in [('FY','FY'),('Q1','FQA'),('H1','HYA'),('Q3','TQA')]:
                args=configure_period(['--year','2024','--period',key.lower(),'--first10'])
                self.assertEqual(set(args),{'--fresh33','--first10'})
                spec=report_period.ACTIVE
                self.assertEqual(spec.context,'CFY2024d'+suffix)
                self.assertEqual(report_period.from_context(spec.context),spec)
                self.assertEqual(report_period.scan_env()['DART_SCAN_CONTEXT'],spec.context)
            for args in (['--year','2026'],['--period','H1'],['--year','2026','--period','Q2'],
                         ['--year','2026','--period','H1','--themes-only']):
                with self.assertRaises(SystemExit):
                    configure_period(args)

    def test_cached_period_import_order(self):
        import subprocess, sys
        from pathlib import Path
        subprocess.run([sys.executable,'-B','-c',
            "import selection_trial50,report_period; "
            "report_period.ACTIVE=report_period.make(2024,'H1'); "
            "import table_search50,choose_filing_table,segment_axis_rules; "
            "assert all(m.PERIOD_SPEC.context=='CFY2024dHYA' for m in "
            "(table_search50,choose_filing_table,segment_axis_rules))"],
            cwd=Path(__file__).parent,check=True)

    def test_first_ten(self):
        validate_options(['--fresh33','--first10'])
        validate_options(['--fresh33','--first10','--live','--themes'])
        for args in ([], ['--live'], ['--fresh33','--live','--etf']):
            with self.assertRaises(SystemExit):
                validate_options(['--first10', *args])
