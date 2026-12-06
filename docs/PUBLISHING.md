# Publishing the v0.2 project

Extract the ZIP and enter `ANNONA_v0.2`. This is a replacement project, not an overlay on v0.1. Open the executed notebook in Jupyter or GitHub (no need to run it to inspect the results). Create an empty **private** GitHub repo first; `.gitignore` excludes raw files. See SOURCES.md before switching to public. The derived data may also require license review; if necessary use a code-only public repository with acquisition instructions and keep the full research bundle private. Do not push the old simulator HTML: it uses obsolete v0.1 edge indexes. Use the included `simulator/migration/migration-preview.html` for the final offline atlas. The final visual design is retained in docs/SIMULATOR_DESIGN.md.

```sh
python -m venv .venv
# Activate environment on your OS, then:
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m annona.validate

git init
git add .
git status --short
git commit -m "ANNONA v0.2: complete research and interactive atlas"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/annona.git
git push -u origin main
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`; on Unix `source .venv/bin/activate`. The included notebook is portable and Colab-compatible: upload the ZIP, extract it, install requirements, open the notebook in the root. The frozen results were generated locally, not on Google's servers. Full rebuild from raw uploads: `python -m annona.data`, `python -m annona.roads`, `python -m annona.experiments`, then `python -m annona.validate`. The geometry stage needs more memory/time than the numerical experiments. Run the full pipeline rather than mixing generated files between versions. The offline simulator is part of v0.2. Rebuild it after regenerating the numerical data with `python simulator/migration/make_preview.py`. For website installation copy the site-only files under `website/` according to `website/INSTALL.md`. The Quarto wrapper, article and Projects listing are supplied; the actual website has not been modified, and the Quarto build has not been run in this environment. Review redistribution terms before any public deployment.
