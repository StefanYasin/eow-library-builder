# Third-party upstream projects & content notices

EOW Library Builder is an independent project by StefanThePro. It is **not affiliated with,
endorsed by, or sponsored by** TerraMaster, Kiwix, the Internet Archive, Survivor Library,
CD3WD, Hugging Face, or any other upstream project.

The MIT license in this repository applies to **this app's source code and documentation**, not
to the content it downloads. Content downloaded by the app remains under its own license/terms.

## Upstream projects used by the app

| Project / source | What we use | License / terms note |
|---|---|---|
| **Kiwix / openZIM / kiwix-tools** (`download.kiwix.org`, Debian `kiwix-tools` package) | ZIM archive discovery + downloads; bundled `kiwix-serve` reader process | Kiwix software is GPL-3.0 (installed as a separate Debian package, invoked as an external process, not linked into this MIT code); individual ZIM contents have their own licenses (e.g. Wikimedia CC BY-SA, Stack Exchange CC BY-SA, iFixit CC BY-NC-SA) |
| **Wikipedia / Wikimedia projects** | Wikipedia Maxi, WikiMed, Wiktionary, Wikisource, Wikibooks, Wikivoyage, Simple English | CC BY-SA (attribution/share-alike); offline ZIMs preserve attribution metadata |
| **Stack Exchange** | Community Q&A ZIMs (Outdoors, DIY/Home Improvement, Gardening, Cooking, Woodworking, Mechanics, Electronics, Biology, Earth Science, Physics, Medical Sciences, Chemistry, Sustainability, Ham, Crafts) | User contributions licensed CC BY-SA; respect attribution when redistributing |
| **iFixit** | Repair guide ZIM | CC BY-NC-SA 3.0; non-commercial reuse only |
| **Survivor Library / Hugging Face dataset `SFRNai/survivor-library-pdfs`** | Full historical PDF set download | The Survivor Library states its collection is overwhelmingly public-domain (pre-1929 US works); a few later/undated items may still be under copyright. Verify before republication. Hugging Face dataset terms also apply. |
| **CD3WD** (`cd3wdproject.org`, Internet Archive `2012_cdw3d_dvd_set`) | Appropriate-technology DVD collection | Free to read and share; individual documents come from NGOs/public agencies and keep their own terms |
| **Internet Archive** | Additional public-domain items via URL/item lists; Prelinger public-domain films (`DuckandC1951`, `Survival1951`, `AboutBan1935`, `EatforHe1954`) | Items follow their own rights statements; check each item |
| **Hugging Face Hub** | `hf download` client + dataset hosting | Python client Apache-2.0; dataset hosted by `SFRNai` |
| **Appropedia / MDWiki / Wikivoyage etc.** | Kiwix ZIM downloads | Their respective open licenses apply |
| **Ready.gov / FEMA** | *Are You Ready? An In-Depth Guide to Citizen Preparedness* (P-2064) English & Spanish | US Government work, public domain |
| **Canadian Red Cross** | *Be Ready* emergency preparedness pocket guide | Freely downloadable publication; keep attribution; review terms before redistribution |
| **World Health Organization (IRIS)** | *Surgical Care at the District Hospital*; *A guidance document for medical teams responding to health emergencies in armed conflicts and other insecure environments* | Freely downloadable WHO publications; check WHO/IRIS terms before redistribution |
| **Médecins Sans Frontières (MSF)** | *Clinical Guidelines — Diagnosis and treatment manual* (English PDF) | Freely downloadable from medicalguidelines.msf.org; MSF reserves copyright — check terms before redistribution beyond personal offline use |
| **ICRC** | *First Aid in an Emergency*; *War Surgery — Working with limited resources in armed conflict and other situations of violence, Vol. 1* | Freely downloadable ICRC publications; check ICRC terms before redistribution |
| **USGS** | *Topographic Map Symbols*; *US Topo Map Symbols* | US Government work, public domain |

## Software dependencies installed in the container
aria2 (GPL-2.0), curl (MIT-like), wget (GPL-3.0), rclone (MIT), rsync (GPL-3.0), p7zip (LGPL),
git (GPL-2.0), tmux (ISC), jq (MIT), file (BSD-like), kiwix-tools / kiwix-serve (GPL-3.0),
`huggingface_hub` (Apache-2.0), `internetarchive` (AGPL-3.0), Python 3.12 (PSF), Debian base packages.

`kiwix-serve` is installed from Debian as a separate program and started as an external process by
`scripts/entrypoint.sh`; it is not linked into this app's MIT-licensed code.

If you redistribute or expose the downloaded library publicly, keep the attribution and license
files from each upstream source and verify their terms for your jurisdiction.
