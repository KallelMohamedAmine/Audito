"""Fixture worker. Fake; never run."""
import yaml


def load(text):
    return yaml.safe_load(text)
