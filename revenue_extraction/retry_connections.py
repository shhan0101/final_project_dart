"""Resume only network-interrupted stage-two companies from one hash-pinned DART run."""
import sys
from pathlib import Path
import re
import shutil
import selection_trial50 as trial

if __name__ == '__main__':
    trial.LIVE = '--live' in sys.argv
    sys.addaudithook(trial.guard)
    import report_period
    report_period.ACTIVE = report_period.pinned_period(sys.argv[2])

from batch33_start import folder, one, read, save
from batch33_detail import main
from pipeline_paths import PIPELINE33


def retry(source_id):
    if not re.fullmatch('[a-zA-Z0-9_-]+',source_id) or not trial.LIVE:
        raise ValueError('expected destination, source and --live')
    source = PIPELINE33/source_id
    dest = folder()
    if dest.exists():
        raise FileExistsError(dest)
    cfg, = source.glob('config-*.json')
    cohort = one(source,'cohort')
    batch, = cfg.with_suffix('').glob('frozen-*.json')
    frozen = read(batch)
    if (read(cfg)['cohort'] != cohort or frozen['settings']!=cfg.name or
            cohort['source']!='DART XML' or not cohort.get('holdings')):
        raise ValueError('input mismatch')
    keep = {}
    todo = []
    for job,x in zip(cohort['cohort'],frozen['results'],strict=True):
        if (job['code'],job['receipt'])!=(x['code'],x['receipt']):
            raise ValueError('cohort mismatch')
        if any(e[1] in ('APIConnectionError','OpenAIConnectionError','APITimeoutError') for e in x['errors']):
            todo.append(x['code'])
        else:
            keep[x['code']]=x
    if not todo:
        raise ValueError('no interrupted records')
    dest.mkdir()
    for tag in ('holdings','routes','packets','reviewed','finance'):
        path, = source.glob(tag+'-*.json')
        read(path)
        shutil.copyfile(path,dest/path.name)
    (dest/'calls').mkdir()
    for path in (source/'calls').glob('*.json'):
        if not re.fullmatch('[a-f0-9]{64}-[a-f0-9]{64}.json',path.name):
            continue
        read(path)
        shutil.copyfile(path,dest/'calls'/path.name)
    save(dest,'cohort',dict(cohort,resumed_from=dict(run=source_id,frozen=batch.name,codes=todo)))
    print('retained',len(keep),'retry',len(todo),flush=True)
    main(reuse=keep)


if __name__=='__main__':
    retry(sys.argv[2])
