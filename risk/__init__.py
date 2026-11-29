"""Database-driven risk pipeline: Phase 1 (weekly table), Phase 2 (models), Phase 3 (initiative roll-up), live scoring.

Every function here reads from the database (or from frames loaded from it). Nothing is hard-coded.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
