# Install ANNONA in Otiose Ruminations

This directory is a website-only addition, not a replacement for the website repository. The actual atlas is `projects/annona/atlas.html`, byte-identical to the tested standalone build. It is self-contained: no external JS, map service, Python server or API key. The article and wrapper are Quarto source files. **Before deploying publicly, resolve third-party redistribution terms in the research repository's `SOURCES.md`, especially ORBIS/gorbit API-derived data.** The atlas embeds derived data; omitting `raw/` is insufficient to clear rights.

1. Copy `projects.qmd` and the entire `projects/` folder into the root of your existing website repository. Merge with any existing `projects/` directory. Do not copy the research repo or the raw archives into your site.
2. In the existing `_quarto.yml`, add this item to `website.navbar.right` between All Essays and About (match indentation):

   ```yaml
       - text: Projects
         href: projects.qmd
   ```

   Under the existing `project.resources` list, append these two entries (keep `home-light.png` and `home-dark.png`):

   ```yaml
     - projects/annona/atlas.html
     - projects/annona/preview.webp
   ```

   The files match the public website configuration observed 6 December 2026. Do not overwrite `_quarto.yml`. No change to `essays.qmd` or `posts/` is needed.
3. If Quarto is installed, run `quarto preview` from the website root. Open Projects, then ANNONA. Verify the iframe and the standalone link, the article's equations and that your normal home/essay pages still work. If the iframe does not fit the available screen, use the standalone atlas link. Quarto itself was not installed in the build environment; final site rendering must be verified in your repository. The standalone atlas was tested in desktop/mobile Chromium; the iframe and automatic resize behavior passed a same-origin `srcdoc` harness. Local HTTP navigation was blocked in the test environment.
4. After rights review and your site preview, commit and push the files and the two additions to `_quarto.yml`. Your existing GitHub Actions deployment renders and publishes Quarto. Expected public URLs: `/projects.html`, `/projects/annona/index.html`, `/projects/annona/atlas.html`, `/projects/annona/methodology.html`. The site has not been modified or deployed by this release.

## Refresh after rebuilding ANNONA

From the research root run `python simulator/migration/make_preview.py` and copy `simulator/migration/migration-preview.html` over `website/projects/annona/atlas.html`. Recheck the article's reported results whenever numerical data changes. Copy only the new atlas to the website, and rerender. The full research release and site copy are separate for reproducibility.
