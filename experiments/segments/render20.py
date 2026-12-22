"""Compatibility entry point. Pass the folder printed by collect50.py."""
from render50 import render
import sys

if __name__=='__main__':
    print(render(sys.argv[1]))
