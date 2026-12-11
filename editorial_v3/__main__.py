import argparse
import json
from pathlib import Path

from .director import read
from .render import DEFAULT_INDEX, render

def main():
    parser = argparse.ArgumentParser(description="本地视觉增强，消费已完成的视频和实际时间轴")
    parser.add_argument("--original",required=True,type=Path)
    parser.add_argument("--timeline",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--work",required=True,type=Path)
    parser.add_argument("--assets",type=Path,default=DEFAULT_INDEX)
    parser.add_argument("--beats",type=Path)
    parser.add_argument("--font")
    parser.add_argument("--limit",type=float)
    args=parser.parse_args()
    result=render(args.original,read(args.timeline),args.output,args.work,index=args.assets,
                  beats=read(args.beats) if args.beats else None,font=args.font,limit=args.limit)
    print(json.dumps({k:result[k] for k in ("status","duration","output","run","elapsed_seconds")},ensure_ascii=False))

if __name__=="__main__":
    main()
