"""Rebuild complete release data and experiments in dependency order, then audit."""
from pathlib import Path
import json
from annona.data import build as build_data
from annona.roads import build as build_roads
from annona.experiments import run
from annona.validate import audit
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
    for name in ['general_files.zip','gorbit-master.zip','itinere_roads.gpkg']:
        if not (ROOT/'raw'/name).is_file():raise FileNotFoundError(f'Place {name} in raw/; see SOURCES.md')
    print(build_data(ROOT));build_roads(ROOT);run(ROOT);report=audit(ROOT);(ROOT/'results/consistency_report.json').write_text(json.dumps(report,indent=2)+'\n');print(report)
