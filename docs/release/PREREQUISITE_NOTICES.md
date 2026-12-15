# Bundled prerequisites: sources and licences

These redistributable prerequisites are bundled unchanged, as published by their vendors. `prerequisites/PREREQUISITES.json`
in each bundle records, for every item, the exact file, version, source URL, retrieval date, sha256 and how it was
verified. They are separate products, distributed under their own licences, and are not covered by the Mimamsa
application or corpus notices (`licences/THIRD_PARTY_NOTICES.md`).

| Prerequisite | Vendor | Licence | Where the licence text is |
| --- | --- | --- | --- |
| .NET runtime and ASP.NET Core runtime (x64) | Microsoft / .NET Foundation | MIT | Shown by the installer; https://github.com/dotnet/runtime/blob/main/LICENSE.TXT |
| Visual C++ v14 redistributable (x64) | Microsoft | Microsoft Visual C++ Redistributable licence terms (redistribution permitted) | Shown by the installer |
| PostgreSQL 18 (EDB Windows installer) | PostgreSQL Global Development Group; installer by EnterpriseDB | PostgreSQL Licence; bundled installer components under their own licences | Shown by the installer; `<PostgreSQL>\doc` after installation |
| Python 3.13 embeddable package (x64) | Python Software Foundation | PSF-2.0 | `LICENSE.txt` in the zip |
| cryptography | Python Cryptographic Authority | Apache-2.0 OR BSD-3-Clause | `.dist-info/licenses` in the wheel |
| cffi | the CFFI authors | MIT-0 | in the wheel |
| pycparser | Eli Bendersky | BSD-3-Clause | in the wheel |
| rpds-py, attrs, jsonschema, jsonschema-specifications, referencing | their authors | MIT | in each wheel |
| typing_extensions | Python Software Foundation | PSF-2.0 | in the wheel |
| pypdfium2 (bundles PDFium) | the pypdfium2 authors; PDFium by Google | BSD-3-Clause, Apache-2.0 (PDFium: BSD-3-Clause; dependency licences in the wheel) | in the wheel |

Mimamsa's setup runs the Microsoft installers silently, and only when their check reports the component as missing.
The PostgreSQL installer runs interactively, so its licence screen is shown. Python and the wheels are unpacked
privately under the installation folder and are not installed system-wide.
