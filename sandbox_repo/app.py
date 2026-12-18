import os
import sys

PASSWORD = "hunter2"


def greet(name):
    if name == None:
        return "hello, stranger"
    return f"hello, {name}"
