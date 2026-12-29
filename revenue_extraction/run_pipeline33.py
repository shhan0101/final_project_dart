"""Run DART extraction, optional stage three and independent V3 theme matching."""
import sys


def configure_period(args):
    import argparse
    import report_period
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument('--year')
    parser.add_argument('--period', type=str.upper, choices=report_period.SPECS)
    params, flags = parser.parse_known_args(args)
    if params.year is not None or params.period is not None:
        if not params.year or not params.period:
            parser.error('Specify both --year YYYY and --period FY|Q1|H1|Q3')
        if any(a.startswith('--from30=') or a in ('--themes-only','--discontinued22') for a in flags):
            parser.error('This mode already has a fixed reporting period')
        try:
            report_period.ACTIVE = report_period.make(params.year, params.period)
        except ValueError as exc:
            parser.error(str(exc))
        if '--etf' not in flags and '--fresh33' not in flags:
            flags.append('--fresh33')
    validate_options(flags)
    return flags


def validate_options(args):
    flags=set(args)
    if '--theme-db' in flags:
        if '--live' not in flags or not flags.intersection({'--themes','--themes-only'}):
            raise SystemExit('--theme-db requires --live and --themes or --themes-only')
        args = [a for a in args if a != '--theme-db']
        flags.remove('--theme-db')
    if '--first10' in flags:
        if '--fresh33' not in flags or flags - {'--fresh33','--first10','--live','--key2','--stage3','--themes'}:
            raise SystemExit('Use --first10 with --fresh33')
        flags.remove('--first10')
    if '--themes-only' in flags:
        if flags - {'--themes-only', '--live', '--key2'}:
            raise SystemExit('RUN_ID --themes-only [--live] [--key2]')
        return
    if '--themes' in flags:
        if '--live' not in flags or flags & {'--sample30', '--discontinued22'}:
            raise SystemExit('Use --themes with --live or --themes-only for offline validation')
        flags.remove('--themes')
        args = [a for a in args if a != '--themes']
    if any(a.startswith('--from30=') for a in args):
        if len(args)!=len(flags) or '--live' not in flags or len(flags-{'--live','--stage3','--key2'})!=1:
            raise SystemExit('NEW_ID --from30=OFFLINE_ID --live [--stage3] [--key2]')
        return
    if '--sample30' in flags and flags!={'--sample30','--etf'}:
        raise SystemExit('offline only: RUN_ID --etf --sample30')
    if '--discontinued22' not in flags and flags-{'--sample30','--etf','--live','--key2','--stage3','--fresh33'}:
        raise SystemExit('unknown pipeline option')

def run_themes():
    # Keep the theme taxonomy permission out of the extraction process.
    import subprocess
    from pipeline_paths import PROJECT_ROOT
    script = PROJECT_ROOT / 'integration' / 'match_run.py'
    flags = [a for a in sys.argv[2:] if a in ('--live', '--key2', '--theme-db')]
    result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(script), sys.argv[1], *flags])
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__=='__main__':
    sys.argv[2:]=configure_period(sys.argv[2:])
if __name__=='__main__' and '--discontinued22' in sys.argv:
    from discontinued22 import main
    main(sys.argv[1:])
    sys.exit()

import selection_trial50 as trial

if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
    if len(sys.argv)<2 or sys.argv[1].startswith('-'):
        raise SystemExit('run_pipeline33.py RUN_ID [--etf] [--live] [--key2] [--stage3]')
    if '--themes-only' in sys.argv:
        run_themes()
        sys.exit()
    import report_period
    source = next((a.split('=',1)[1] for a in sys.argv[2:] if a.startswith('--from30=')), None)
    if source is not None:
        report_period.ACTIVE = report_period.pinned_period(source)
    elif not trial.LIVE and '--etf' not in sys.argv and '--fresh33' not in sys.argv:
        report_period.ACTIVE = report_period.pinned_period(sys.argv[1])
    from batch33_start import start,folder,one
    from batch33_detail import main
    if trial.LIVE or '--etf' in sys.argv or '--fresh33' in sys.argv:
        if any(a.startswith('--from30=') for a in sys.argv[2:]):
            from batch33_start import live30
            live30(next(a.split('=',1)[1] for a in sys.argv[2:] if a.startswith('--from30=')))
        else:
            start()
        if not trial.LIVE:
            if '--sample30' in sys.argv:
                from offline30 import verify_sample
                print(verify_sample(folder()))
            from collections import Counter
            print(Counter(p['revenue']['route'] for p in one(folder(),'packets')))
            sys.exit()
    else:
        one(folder(),'reviewed')
    main()
    if '--stage3' in sys.argv or '--themes' in sys.argv:
        from stage3 import run_checked
        dest=folder()
        for company in one(dest,'cohort')['cohort']:
            run_checked(dest,company['code'],trial.LIVE)
    if '--themes' in sys.argv:
        run_themes()
