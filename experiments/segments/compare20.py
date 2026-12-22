"""Compatibility entry point. Pass the folder printed by collect50.py."""
from compare50 import evaluate
import sys

if __name__=='__main__':
    print(evaluate(sys.argv[1]))
