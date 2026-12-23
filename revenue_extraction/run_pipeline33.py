"""Run stages one and two, optionally integrating eligible results with --stage3."""
import sys
if __name__=='__main__' and '--discontinued22' in sys.argv:
    from discontinued22 import main
    main(sys.argv[1:])
    sys.exit()

import selection_trial50 as trial

if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
    from batch33_start import start,folder,one
    from batch33_detail import main
    if len(sys.argv)<2 or sys.argv[1].startswith('-'):
        raise SystemExit('run_pipeline33.py RUN_ID [--etf] [--live] [--key2] [--stage3]')
    if trial.LIVE or '--etf' in sys.argv:
        start()
        if not trial.LIVE:
            from collections import Counter
            print(Counter(p['revenue']['route'] for p in one(folder(),'packets')))
            sys.exit()
    else:
        one(folder(),'reviewed')
    main()
    if '--stage3' in sys.argv:
        from stage3 import run
        dest=folder()
        for company in one(dest,'cohort')['cohort']:
            run(dest,company['code'],trial.LIVE)
