"""Fixture file with intentionally seeded issues for static-analysis tests."""

import os


def add_item(item, items=[]):
    items.append(item)
    return items
