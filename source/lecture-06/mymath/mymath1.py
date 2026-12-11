#!/usr/bin/env python
# coding: utf-8

def square_plus_1(x):
    return x * x + 1

# print(square_plus_1(5))   # This always runs (even when imported)

if __name__ == "__main__":
    print(square_plus_1(5))    # runs only when executed directly

