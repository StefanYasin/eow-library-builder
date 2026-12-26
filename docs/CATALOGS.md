# Curated catalog packs

The standard phases include verified, openly distributable reference sets. URL lists are plain
text with one entry per line:

```
relative/path/inside/library|https://direct.example/file.pdf
```

Lines starting with `#` are comments; destinations must be relative, contain no `..`, and keep the
same relative path inside the library root. `40_official_pdfs` downloads the official guide list
plus the preparedness, medical, and maps catalogs; `60_extras` downloads the extras list, the film
catalog, and your custom URL queue.

## Packs

| File | Phase | Contents | Source / terms |
|---|---|---|---|
| `scripts/urls/official_pdfs.txt` | 40 | Starter official guide | 9/11 Commission Report (US Government public domain) |
| `scripts/urls/catalogs/preparedness.txt` | 40 | FEMA/Ready.gov *Are You Ready?* guide (English + Spanish), Canadian Red Cross *Be Ready* pocket guide | US Government public domain; Red Cross freely downloadable publication (keep attribution) |
| `scripts/urls/catalogs/medical.txt` | 40 | WHO *Surgical Care at the District Hospital*, WHO *Medical Teams Responding to Health Emergencies*, MSF *Clinical Guidelines*, ICRC *First Aid in an Emergency*, ICRC *War Surgery Vol. 1* | WHO/ICRC/MSF freely downloadable official publications; check publisher terms before redistribution |
| `scripts/urls/catalogs/maps.txt` | 40 | USGS *Topographic Map Symbols*, USGS *US Topo Map Symbols* | USGS public domain |
| `scripts/urls/catalogs/films.txt` | 60 | Public-domain Prelinger films from the Internet Archive: *Duck and Cover* (1951), *Survival Under Atomic Attack* (1951), *About Bananas* (1935), *Eat for Health* (1954) | Prelinger Archives public-domain films hosted by Internet Archive |
| `scripts/urls/banned_declassified.txt` | 50 | User-extensible list of public-domain declassified/censored documents | Add your own verified links |
| `scripts/urls/extras.txt` | 60 | User-extensible maps/software/misc | Add your own verified links |
| `scripts/urls/archive_items.txt` | 30 | Internet Archive item IDs, default CD3WD DVD set | Item-specific rights statements apply |

## Full topographic maps

Full-resolution USGS and NRCan topo map sheets are large, region-specific products (often GeoPDF)
rather than a single static URL. The built-in maps catalog includes the official symbol guides;
add your region's sheets through the dashboard **Custom URL Queue** or the relevant list:

- **USGS:** https://ngmdb.usgs.gov/topoview/ (US Topo / Historical Topo GeoPDF)
- **NRCan:** https://natural-resources.canada.ca/maps-tools-publications/maps/topographic-maps
  (National Topographic System / GeoGratis)

Downloaded map PDFs under `Official_Guides/Maps/` and `Extras/Custom/` are immediately searchable
in the dashboard file browser.

## Adding or updating a pack

1. Verify the URL returns the expected content type and size with `curl -IL` (or a browser).
2. Confirm the license/terms allow offline storage and redistribution; record attribution in
   [THIRD_PARTY.md](THIRD_PARTY.md) and this page.
3. Append `path|https://url` to the appropriate file under `scripts/urls/`.
4. Run `python -m pytest -q` (format and safety checks live in `tests/test_url_lists_and_scripts.py`).
5. Open a pull request using the template.
