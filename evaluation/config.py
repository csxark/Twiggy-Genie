from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "evaluation" / "reports"
PRICING_PATH = Path(__file__).with_name("pricing.json")
