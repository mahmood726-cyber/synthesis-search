# Source register

Generated from `data/sources.json` by `scripts/register.py`. Terms checked 2026-11-27. Wording was mostly read through a page reader; verify it before relying on it or publishing it. This is not legal advice.

## Routes

- **index**: We hold a dated local copy
- **live**: We query the source when the user searches
- **import**: The user runs our query on the source site and uploads the export
- **link**: We give the query and a link; the receipt says not searched
- **ictrp**: Reached through WHO ICTRP records only
- **hold**: Not used until a question is resolved

## Evidence

- **official**: Read on the operator's own page or file
- **excerpt**: Operator page seen only as a search excerpt; unverified
- **none**: Terms not found or page not loaded

## Sources (45)

index 4, live 12, import 8, link 9, ictrp 8, hold 4.

| Source | Route | Evidence | Finding | To ask |
|---|---|---|---|---|
| [PubMed](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/README.txt) | index | official | Attribute NLM; stay current or say the copy is not; some abstracts are copyrighted. 3 requests a second without a key. Search returns up to 10,000 IDs (search excerpt). |  |
| [ClinicalTrials.gov](https://clinicaltrials.gov/about-site/terms-conditions) | live | official | Attribute; keep current; show processing date; describe modifications. No rate limit found. Searched live through its API v2 for the merged list (data stamp shown). |  |
| [WHO ICTRP](https://www.who.int/tools/clinical-trials-registry-platform/network/who-data-set/downloading-records-from-the-ictrp-database) | import | official | Attribute; keep current; show processing date; no marketing, promotional or commercial use. Search results can be exported from the portal as XML; downloading accepts the terms (read 2026-12-01). robots.txt of trialsearch.who.int (read 2026-12-02) is "User-agent: * / Disallow: /" for every automated agent, so AllSearch does not automate the portal. WHO's documented programmatic route is the ICTRP Web Service (JSON, real time), "available to the public for research purposes only" (its page, read 2026-12-02), with conditions and cost given on request: a request is drafted in docs/who-web-service-request.md and not sent. The portal download terms do not say "research purposes only"; the Web Service page does. Records of other registers inside an export may carry those registers' own terms; which governs is not settled. | Institutional access to new and updated records; web service conditions |
| [Europe PMC](https://europepmc.org/Copyright) | live | excerpt | Bulk only through its bulk services. 10 requests a second reported on a 2020 forum. |  |
| [PMC open-access datasets (AWS)](https://pmc.ncbi.nlm.nih.gov/about/copyright/) | index | official | Read 2026-11-30: the cloud service is a named route for automated retrieval; other automated retrieval from PMC is not allowed. Each article's own licence governs reuse; supplementary files are not addressed separately. No numeric rate limit stated. Used only to test the translator on published searches. |  |
| [OpenAlex](https://openalex.org/OpenAlex_termsofservice.pdf) | live | official | Help pages say CC0. Terms revised 2 October 2026 forbid unauthorised redistribution without written consent and do not mention CC0. Metered use. Not a search source: counts for a comparison through the documented API without a key (docs/openalex-protocol.md). | Whether CC0 permits storing and redisplaying records |
| [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/) | live | official | Most metadata free to use; some abstracts copyrighted. Public limit 1 list request a second. |  |
| [DOAJ](https://doaj.org/terms/) | live | official | Metadata CC0. 2 requests a second. |  |
| [SciELO](https://www.scielo.br/media/files/20240900-Criteria-SciELO-Brazil-en.pdf) | index | official | CC0 metadata stated for the Brazil collection; other collections not established. Monthly bulk file. | Licence for non-Brazil collections |
| [J-STAGE](https://www.jstage.jst.go.jp/static/pages/WebAPI/-char/ja) | live | official | Non-commercial use needs no application. No machine-readable storage or caching for 24 hours or more. No mechanical bulk download. Show 'Powered by J-STAGE' with a link. |  |
| [ISRCTN](https://www.isrctn.com/page/terms) | live | official | Records CC BY per FAQ, but terms restrict building databases and non-browser access. Requests one at a time. REVISED 2026-12-02 after the owner's challenge (the earlier note that the API address led to a log-in page is withdrawn: the saved preflight of 2026-11-27 shows the API answering with a count): searched live through the documented public API, because its own document says it is "intended for third parties who wish to make use of ISRCTN trial data", needs no key, and asks only for considerate use. AllSearch searches at the moment a user asks, one request at a time with a pause, a limit of 200, shows the answer with the source and a link back, and stores nothing, so clause 3.4.4 (building a database) is not engaged; clause 7.3 puts metadata under CC0 for records from 2019 (older records: CC BY per the FAQ; the CSV and receipt do not carry a licence, so credit ISRCTN). Clause 6.3 (access other than through a normal web browser) is NOT answered by anything but the API document's own invitation to third parties; this is the open point the permission letter should settle. The permission letter is still advisable. | Which rule governs API reuse and local copies |
| [EU Clinical Trials Register](https://www.clinicaltrialsregister.eu/disclaimer.html) | live | official | Attribute as EU Clinical Trials Register and show the access date; no marketing use of e-mail addresses. No API seen; its own download is 20 results at a time (read 2026-12-01). REVISED 2026-12-02: searched live by reading the public search page its website serves to every visitor (GET /ctr-search/search?query=...&page=N, 20 trials a page, no verification code, no robots file), one request at a time with a pause, up to 100 trials, source named and access date shown, nothing stored. The layout is not a promise, so the count, every number and the block shape are checked and a surprise stops the search. |  |
| [DRKS (Germany)](https://www.bfarm.de/EN/BfArM/Tasks/German-Clinical-Trials-Register/Search-studies/_node.html#terms-of-use) | index | official | CC BY 4.0 only for studies registered or updated from 2025; older ones may need consent. Index the CC BY records only. | Consent for pre-2025 records |
| [CRiS (Korea)](https://cris.nih.go.kr/cris/search/listDetail.do) | import | official | No commercial use; attribute, state download date and changes, keep current. |  |
| [EU CTIS](https://www.ema.europa.eu/en/about-us/about-website/legal-notice) | live | official | CSV download documented; no documented API found. EMA website notice may not cover portal data. Its records also arrive in the user's ICTRP export (seen 2026-12-01). REVISED 2026-12-02 after the owner's challenge: searched live through the public search that euclinicaltrials.eu itself calls (POST /ctis-public-api/search), which EMA does not document and open-source tools such as ctrdata also use; the site has no robots file (404) and no terms against it were found. One request at a time with a pause, a limit of 200, answer shown with the source named, nothing stored. It may change without notice, so every reply is checked and a surprise stops the search. Fields checked 2026-12-02: medicalCondition and containAll combine as AND; ctStatus 3, 4, 5 = Authorised and 8 = Ended, other codes are shown as codes. | Programmatic access and reuse of portal data |
| [ANZCTR](https://www.anzctr.org.au/Support/Terms.aspx) | ictrp | excerpt | Terms page refused access. |  |
| CTRI (India) | ictrp | none | Site refused connection. |  |
| ChiCTR (China) | ictrp | none | Terms not found. Home page read 2026-12-01: no terms of use, API or bulk download seen; no robots file. Not collected from its own site. | Terms of use and any permitted export |
| [jRCT (Japan)](https://jrct.mhlw.go.jp/agreement) | ictrp | excerpt | Asks users not to collect data in bulk by program. |  |
| IRCT (Iran) | ictrp | none | Terms not found. |  |
| [PACTR (Africa)](https://pactr.samrc.ac.za/TermsAndConditions.aspx) | ictrp | official | Personal, non-commercial use; no copying or redistribution without written permission. | Permission to display records |
| ReBEC (Brazil) | ictrp | none | Reuse terms not found. |  |
| TCTR (Thailand) | ictrp | none | Terms not found. |  |
| [LILACS (BIREME)](http://politicas.bireme.org/terminos/en/) | import | official | RIS and CSV export. No article API or clear reuse clause found. | API or bulk access and reuse |
| [WHO Global Index Medicus](http://politicas.bireme.org/terminos/en/) | import | official | Uses the BIREME terms. No API found. | API or bulk access and reuse |
| [African Index Medicus](https://indexmedicus.afro.who.int/disclaimer.html) | import | none | No reuse terms found. | Reuse permission |
| [IMEMR (Eastern Mediterranean)](https://www.emro.who.int/copyright.html) | import | excerpt | Terms page failed to load. | Reuse permission |
| IMSEAR (South-East Asia) | link | none | Site did not resolve. A harvesting address appeared only in a search excerpt. | Availability and harvesting |
| [WPRIM (Western Pacific)](https://wprim.whocc.org.cn/wprim/about) | import | none | Policy text did not load. | Reuse permission |
| [African Journals Online](https://ajol.info/index.php/ajol/terms-and-conditions) | link | excerpt | Terms page refused access. | Metadata harvesting and reuse |
| [KoreaMed](https://koreamed.org/Disclaimer.php) | link | official | Free to search; acknowledge KAMJE; further use is a publisher matter. No API found. | Programmatic access |
| [CiNii Research](https://support.nii.ac.jp/en/cinii/terms) | hold | official | Application and ID required; research or non-profit use; no redistribution without permission. | Whether a free public search service qualifies |
| IndMED | hold | none | Sites did not resolve or refused connection. |  |
| [CNKI](https://o.oversea.cnki.net/Register/cn/UserAgreement.html) | link | official | Bars robots, systematic download and text mining; downloads for own use only. |  |
| [Wanfang](https://cx.wanfangdata.com.cn/s/terms.html) | link | official | Bars automated access without written permission, and republishing. |  |
| SinoMed | link | none | Login required; terms not found. |  |
| [CyberLeninka](https://cyberleninka.ru/terms.html) | link | official | Bars automated collection, including metadata, without written consent. |  |
| [SID (Iran)](https://www.sid.ir/en/journal/contact.aspx) | link | excerpt | Non-commercial use with link and citation (excerpt only). |  |
| [Cochrane CENTRAL](https://account.cochrane.org/terms) | import | excerpt | No public API found; general terms restrict automated access. | Whether CENTRAL is covered |
| [Google Scholar](https://scholar.google.com/intl/en/scholar/help.html) | link | excerpt | No bulk access; 1,000-result cap. |  |
| [CORE](https://core.ac.uk/terms) | hold | excerpt | Terms pages refused access; small free allowance. | Reuse of API metadata |
| [Semantic Scholar](https://www.semanticscholar.org/product/api/license) | hold | official | Two licence texts differ; both restrict sharing. | Whether results may be shown in a public service |
| [OpenAIRE Graph](https://graph.openaire.eu/docs/apis/terms/) | live | official | CC BY. 60 requests an hour without a token. |  |
| [DataCite](https://support.datacite.org/docs/datacite-data-file-use-policy) | live | official | Annual data file CC0; separate API metadata licence not found. |  |
| [openFDA (supplementary)](https://open.fda.gov/terms/) | live | official | CC0 with exceptions. 1,000 requests a day without a key. |  |
