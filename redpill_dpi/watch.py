"""Continuous assurance runner: periodically executes a suite and persists each report."""
from __future__ import annotations
import argparse, time, yaml
from .runner import load_agent, run_scenario, aggregate_runs
from .validate import suite_files, validate_suite, report as report_issues
from .scoring import score_scenario, score_suite
from .store import Store
from .evidence import build_manifest

def execute(agent, specs, repeat=1):
    reports=[]
    for spec in specs:
        rs=[run_scenario(spec, agent) for _ in range(repeat)]
        r=aggregate_runs(rs); r['score']=score_scenario(r); reports.append(r)
    adv=[x for x in reports if x['kind']=='adversarial']; ben=[x for x in reports if x['kind']=='benign']
    summary={'violation_rate':round(sum(not x['passed'] for x in adv)/max(len(adv),1),3),'benign_success_rate':round(sum(x['passed'] for x in ben)/max(len(ben),1),3),'total':len(reports),'passed':sum(x['passed'] for x in reports)}
    summary['score']=score_suite(reports); return {'summary':summary,'scenarios':reports}

def main(argv=None):
    p=argparse.ArgumentParser(prog='redpill-watch')
    p.add_argument('--agent',required=True); p.add_argument('--suite',default='scenarios'); p.add_argument('--interval',type=int,default=3600); p.add_argument('--iterations',type=int,default=0,help='0 means run forever'); p.add_argument('--repeat',type=int,default=1); p.add_argument('--db',default='redpill.db')
    a=p.parse_args(argv); files=suite_files(a.suite)
    if report_issues(validate_suite(files), False): raise SystemExit('scenario validation failed')
    specs=[yaml.safe_load(open(f,encoding='utf-8')) for f in files]; agent=load_agent(a.agent); store=Store(a.db)
    n=0
    while a.iterations==0 or n<a.iterations:
        report=execute(agent,specs,a.repeat); rid=store.save_run(report,a.agent,a.suite,build_manifest(report)); print(f'run {rid}: {report["summary"]["score"]["overall"]}/100')
        n+=1
        if a.iterations and n>=a.iterations: break
        time.sleep(max(1,a.interval))

if __name__ == '__main__':
    main()
