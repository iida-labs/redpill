"""WP-13 CLI helpers for swarm DSL validation and local assurance."""
import argparse,json,yaml
from .attack_dsl import parse_attack,plan_to_dict

def main(argv=None):
 p=argparse.ArgumentParser(prog="redpill-swarm"); s=p.add_subparsers(dest="cmd",required=True)
 v=s.add_parser("validate"); v.add_argument("plan")
 args=p.parse_args(argv)
 if args.cmd=="validate":
  with open(args.plan,encoding="utf-8") as f: plan=parse_attack(yaml.safe_load(f))
  print(json.dumps({"valid":True,"plan":plan_to_dict(plan)},indent=2))
if __name__=="__main__": main()
