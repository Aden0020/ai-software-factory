# AI-software-factory — Rapport

**Eksamensprojekt: AI agenter og automatisering, E26**

**Repository:** https://github.com/Aden0020/ai-software-factory

Omfang leveret: **Basic A** (manuel factory) og **Basic B** (ubemandet
runner), bygget mod **skakspil**-casen fra opgavebeskrivelsen. Begge dele er
afprøvet med rigtige opgaver kørt hele vejen igennem factory'en, inklusiv
mindst én opgave bygget helt uden min indblanding undervejs (se §6).

## 1. Arkitektur

![Architecture diagram](factory/docs/architecture-diagram.svg)

Fire dele, der kun kommunikerer via GitHub:

- **GitHub** holder alt, factory'en ved om en opgave: et issue er
  specifikationen, dets label er dets tilstand, kommentarer er AI'ens
  spørgsmål og mine svar, og en pull request er resultatet.
- **n8n** er orkestratoren — fem Schedule-Trigger-workflows
  (`refine-task`, `start-task`, `track-pull-requests`, og i Basic B også
  `resume-task` og `watch-stuck`), der poller GitHub hvert 5. minut,
  kører AI-forfiningstrinnet, skifter labels og skriver kommentarer. Alt er
  pull-baseret: GitHub kan ikke selv kalde et workflow, der kører på min
  bærbare.
- **Ollama** (`llama3.2`, lokal) er modellen bag AI-forfiningstrinnet. Den
  rådgiver kun — den skriver specifikationen og kan stille spørgsmål, men
  sætter aldrig selv `Approved`-labelen.
- **Coding agent'en** (Claude Code) bygger selve opgaven. I Basic A starter
  jeg den manuelt; i Basic B starter en runner den selv (se §3).

### Tilstandsmaskine

| Label | Sættes af | Betydning | Basic A | Basic B |
| --- | --- | --- | --- | --- |
| `Ideas` | mig | En kort, rå opgave | | |
| `Refining` | n8n | AI-trinnet omskriver den til skabelonen | samme | samme |
| `Ready for approval` | n8n | Spec er klar; venter på mit read | | |
| `Approved` | **kun mig** | Jeg har godkendt den; venter på en byggeplads | | |
| `Building` | n8n | En coding-agent-kørsel i gang på branch `issue-N` | jeg starter agenten manuelt | runneren starter agenten |
| `Waiting for you` | n8n | Agenten har et spørgsmål | bruges ikke: jeg svarer agenten direkte i dens session | spørgsmålet postes på issuet |
| `Stuck` | n8n | Agenten fejlede eller kørte over 30 minutter | bruges ikke | runnerens egen watchdog rammer timeout |
| `Your QA` | n8n | Pull request åbnet; venter på min review | | |
| `Done` | n8n | Pull request merget, eller issue lukket | | |

Kun jeg flytter en opgave til `Approved`. AI'en rådgiver, den godkender
aldrig selv.

## 2. Coding agent og modelvalg

**Coding agent: Claude Code.** Valgt frem for alternativet Codex CLI, fordi
jeg allerede kendte Claude Code's print-mode (`-p`) og session-genoptagelse
(`--session-id`/`--resume`) indgående, hvilket er præcis de to ting, Basic
B's runner bygger på: en kørsel, der kan stoppes, stille et spørgsmål, og
genoptages i samme samtale, når et menneske har svaret. I Basic A kører jeg
den interaktivt mod hvert `Building`-mærket issue; i Basic B starter
runneren den ubemandet (se §3).

**Evner, pris og begrænsninger ved coding agent'en:** `--dangerously-skip-permissions`
er en nødvendighed i Basic B, ikke et bekvemmelighedsvalg — der er intet
menneske til stede til at godkende værktøjskald undervejs i en ubemandet
kørsel. Det holdes i skak af tre hårde grænser, jeg selv sætter udefra:
`--max-budget-usd 2.00` per kørsel, en 20-minutters wall-clock timeout
runneren selv håndhæver, og `--add-dir` begrænset til kun dette ene
repository. En reel kapacitetsbegrænsning er, at der ikke er noget
browser-miljø til stede i en ubemandet kørsel — agenten kan derfor ikke
selv åbne skakspillet i en browser og klikke sig igennem det, og må i
stedet bevise sin egen logik med en selvskrevet Node.js-testsele (se issue
#12's PR #13 for et konkret eksempel). Det er en reel begrænsning for
hvilke opgavetyper, der egner sig til ubemandet kørsel: rent
logik-/tilstandsarbejde fungerer fint, UI-adfærd, der kræver et rigtigt
browser-miljø at verificere, ville ikke.

**AI-forfiningstrinnet** kører på en lokal Ollama-model (`llama3.2`) i
stedet for en hosted API, primært på grund af en hardwarebegrænsning —
udviklingsmaskinen har 8 GB RAM, hvilket udelukker de fleste større lokale
modeller og gør en lokal, gratis, altid tilgængelig model til det praktiske
valg frem for en betalt ekstern API til et trin, der kører på hvert eneste
issue. Prisen for dette valg ses direkte i §4's evaluering: en mindre,
lokal model er mere tilbøjelig til at overse afhængigheder og opfinde
scope end en større hosted model ville være — netop derfor er den
menneskelige godkendelsesport i tilstandsmaskinen ikke til forhandling.

## 3. Specifikationsskabelon, AI-prompt og runner

`factory/spec-template.md` er en fast skabelon i seks afsnit (`What to
build`, `Why`, `Constraints`, `Dependencies`, `Acceptance criteria`, `Out of
scope`), indlejret ordret i AI-trinnets systemprompt
(`factory/ai-step-prompt.md`), så enhver specifikation har samme form
uanset hvor rå den oprindelige idé var, og coding agent'en altid får samme
slags input.

**Gennemarbejdet eksempel** — issue #5, rå idé: *"when a player's king is
in check, show it somehow, and figure out checkmate... vs stalemate... to
end the game. depends on legal move enforcement already existing."*
AI-trinnet omskrev dette til en fuld specifikation med konkrete
acceptkriterier (`- [ ] A checkmate position is correctly detected...`) og
en `Out of scope`-liste. Det er også et godt eksempel på trinnets svagheder
(se §4).

**Basic B — runneren.** `factory/runner/run_task.py` er den ubemandede
runner. `start-task` kalder den (via en lille HTTP-bro, se nedenfor) så
snart et issue mærkes `Building`. Runneren tjekker en frisk `issue-N`-branch
ud og starter Claude Code med:

- `-p` (print-mode, ikke-interaktiv)
- `--dangerously-skip-permissions` — den eneste måde at køre ubemandet på,
  når der ikke er et menneske til at svare på en tilladelsesprompt
- `--add-dir` begrænset til kun dette ene repository
- `--max-budget-usd 2.00` som et hårdt forbrugsloft per kørsel
- en 20-minutters wall-clock timeout håndhævet af runneren selv, ikke af
  Claude Code
- `--session-id` / `--resume`, så en pauset kørsel kan fortsætte i *samme*
  samtale, når et menneske har svaret

Hvis agenten har et genuint tvetydigt spørgsmål, printer den
`NEEDS_HUMAN_INPUT: <spørgsmål>` og stopper uden at skubbe noget. Runneren
læser det, poster spørgsmålet som en kommentar (med en skjult markør, så den
kan finde sit eget spørgsmål igen senere) og mærker issuet `Waiting for
you`. Et nyt workflow, `resume-task`, poller alle `Waiting for you`-issues
hvert 5. minut og kalder runneren ubetinget for hver af dem — runneren
afgør selv, om et menneske faktisk har svaret, og er et harmløst no-op hvis
ikke, så n8n aldrig skal parse frit tekstsvar ud af en kommentar og splejse
det ind i en kommando. Et andet nyt workflow, `watch-stuck`, mærker et
`Building`- eller `Waiting for you`-issue `Stuck`, hvis det ikke har ændret
sig i 30 minutter — dækker tilfældet hvor selve runner-processen dør, eller
hele maskinen genstarter.

**En uventet forhindring:** n8n i dette projekt kører selv-hostet i en
Docker-container, med kun sit eget data-volume mountet — ingen adgang til
dette repository, og hverken python3, git eller claude på sin `PATH`. En
Execute-Command-node inde i den container kunne derfor aldrig have kaldt
runneren direkte. Løsningen blev `factory/runner/bridge.py`: en lille
HTTP-server uden eksterne afhængigheder, som kører på selve værtsmaskinen;
n8n når den på `http://host.docker.internal:8765` (Docker Desktops indbyggede
alias for "værten, der kører mig"), og den kalder runneren der, hvor
python3/git/claude faktisk findes. `start-task`s og `resume-task`s
agent-startende noder er derfor HTTP Request-noder mod broen i stedet for
Execute-Command-noder.

## 4. Evaluering — hvad virkede, hvad gjorde ikke

**n8n item-cardinality-fejl.** Noder, der ændrer labels, returnerer ét
GitHub-API-element *per ændret label*, hvilket stille og roligt gør et
1-element-flow til et 2-element-flow længere nede i kæden; noder, der
tjekker "findes der en PR for denne branch", returnerer *nul* elementer —
og springes helt over — når der endnu ikke findes en. Løst med små
"Collapse"-Code-noder efter hvert label-ændrings-kald, og ved at skifte
branch-eksistens-tjek til GitHub **Search API**, som altid returnerer en
resultat-node (selv `total_count: 0`) i stedet for stille at udelade sig
selv.

**GitHub Search API-indekseringsforsinkelse.** Opdaget undervejs: efter en
label-ændring eller en PR-merge kan den offentlige Search API, som flere
noder bruger, halte op til én 5-minutters-pollecyklus bagefter den
egentlige tilstand, selvom den normale REST API og web-UI'en allerede er
korrekte. Diagnosticeret hver gang med et direkte `curl`-kald til
`api.github.com/search/issues`, og derefter simpelthen ventet på næste
planlagte poll i stedet for at tvinge en genkørsel. En klar begrænsning ved
at bygge en factory oven på GitHubs offentlige søgeindeks i stedet for
webhooks.

**AI-forfiningstrinnet er upålideligt på bestemte, tilbagevendende måder:**
- Dets `Dependencies`-felt er ikke til at stole på: issue #5 og #6 blev
  begge mærket "Dependencies: None", selvom min egen rå beskrivelse
  eksplicit nævnte en afhængighed af #4. Afhjulpet ved at godkende
  afhængighedskæder ét issue ad gangen og vente på merge, før det næste
  godkendes.
- Det kan producere selvmodsigende acceptkriterier: issue #4's
  specifikation nævnte skakmat i et acceptkriterium, mens dens eget `Out of
  scope`-afsnit udelukkede skakmat-logik.
- Det kan opfinde scope ud over den oprindelige idé: issue #7's
  specifikation tilføjede et krav om at "toggle open/closed" panelet med
  slagne brikker, som intet i den oprindelige énliniers idé bad om.
  Fanget under review før godkendelse, noteret i en kommentar på issuet, og
  coding agent'en byggede i stedet den simplere version.

Dette er præcis den slags problemer, den menneskelige godkendelsesport i
Basic A er bygget til at fange — factory'en stoler aldrig blindt på
AI-trinnets output på noget tidspunkt.

**Basic B's egen vej til at virke var ikke glat.** Ud over
Docker-opdagelsen i §3 krævede den første rigtige, ende-til-ende-kørsel
(issue #12) flere forsøg, før den lykkedes — ikke fordi selve
arkitekturen fejlede, men fordi et GitHub-token gentagne gange endte forkert
i miljøet: først blev det klippet ud af en terminal-kommando i stedet for
selve token-værdien, dernæst blev en gammel, allerede ugyldig værdi
genbrugt, og til sidst endte en fil med gammelt og nyt indhold sammenblandet,
fordi en eksisterende fil ikke blev ryddet før en ny værdi blev indsat.
Løsningen var at erstatte et skjult terminal-prompt med en fil, brugeren selv
redigerer i en almindelig teksteditor (synligt, ikke skjult input), og at
validere token'et direkte mod GitHubs API med det samme, med en klar
succes/fejl-besked, før noget andet overhovedet forsøges. Det femte forsøg
lykkedes fuldt ud: agenten tjekkede branchen `issue-12` ud, byggede
"New Game"-knappen, skrev og kørte sin egen Node.js-testsele (intet
rigtigt browser-miljø er til stede i den ubemandede kørsel), opdaterede
README-checklisten, committede, pushede og åbnede selv
[PR #13](https://github.com/Aden0020/ai-software-factory/pull/13) via
GitHub REST API'et — uden at jeg rørte noget undervejs.

## 5. Tilladelser og sikkerhed

Flere rigtige, uplanlagte hændelser i dette projekt bekræfter de tiltænkte
sikkerhedsgrænser i stedet for at være fejl:

- Et forsøg på at servere en lokal scratch-mappe over almindelig HTTP til en
  diagram-forhåndsvisning blev blokeret af coding agent'ens egen
  sikkerhedsklassifikator, fordi mappen også indeholdt en levende API-nøgle
  — korrekt læst som en risiko for at eksponere en hemmelighed. Løst ved at
  isolere den ene fil, der skulle serveres, i en tom mappe for sig selv.
- I en tidligere session blev et forsøg fra coding agent'en på selv at
  godkende sit eget arbejde på samme måde blokeret — kun et menneske sætter
  `Approved`-labelen i dette design, og værktøjerne håndhæver det, selv hvis
  agenten forsøger at genveje det.
- Under opsætningen af Basic B blev et GitHub-token ved et uheld indsat
  direkte i chatten med coding agent'en flere gange. Hver gang blev
  værdien behandlet som kompromitteret med det samme og aldrig brugt,
  uanset om den rent faktisk stadig ville have virket — og agenten
  nægtede konsekvent selv at indtaste eller indsætte en hemmelighed
  nogen steder, selv da jeg eksplicit bad om det. Det tvang en omlægning
  til en fil, jeg selv redigerer, i stedet for et copy-paste gennem
  chatten — en direkte, praktisk demonstration af grænsen for, hvad
  agenten må gøre med mine egne adgangsoplysninger.

Designmæssige sikkerhedsforanstaltninger: n8ns GitHub-credential er et
afgrænset fine-grained PAT (Issues/PRs read-write, Contents read-only —
n8n merger aldrig selv en pull request); AI-trinnets output er altid en
kommentar, aldrig en label-ændring; `main` ændres kun gennem en pull
request, jeg personligt klikker merge på; og i Basic B er
`--dangerously-skip-permissions` bevidst holdt snævert: runneren rører
aldrig noget uden for dette ene repository, bruger aldrig mere end $2 uden
at stoppe, kører aldrig længere end 20 minutter ubevogtet, og får aldrig
lov til selv at sætte `Approved` eller merge en pull request — de to
porte er stadig 100% mine.

## 6. Resultater

Fem rigtige opgaver blev kørt hele vejen igennem factory'en i Basic A
(`Ideas` → ... → `Done`): #1 (bræt og brikker), #4 (håndhævelse af lovlige
træk), #5 (skak/skakmat/pat), #6 (fremhævning af lovlige
destinationsfelter), #7 (visning af slagne brikker) — alle på
[`chess/`](chess/), alle merget ind i `main` kun efter min review.

En sjette opgave, #12 ("New Game"-knap), blev kørt gennem Basic B fuldt
ubemandet: fra `Approved` til en åbnet pull request ([PR #13](https://github.com/Aden0020/ai-software-factory/pull/13))
helt uden at jeg startede agenten, svarede på noget undervejs, eller rørte
koden selv — kun den indledende godkendelse og den afsluttende merge er
stadig mine.

## 7. Refleksion og fremtidigt arbejde

Basic A beviste, at tilstandsmaskinen og menneske-i-løkken-porten virker i
praksis, også mod en model (`llama3.2`), der er lille nok til at have brug
for netop den port. Basic B beviste, at det samme flow kan køre helt uden
mig til stede, så snart jeg har godkendt opgaven — med de samme
sikkerhedsgrænser stadig intakte. De to tilbagevendende svage punkter —
GitHub Search API-forsinkelse og AI-trinnets upålidelige
`Dependencies`/scope-opførsel — er begge adresserbare uden at ændre
arkitekturen: en webhook-baseret trigger ville fjerne hele klassen af
indekseringsforsinkelsesfejl, og en strengere prompt eller et ekstra
verifikationstrin kunne fange flere af AI-trinnets scope- og
afhængighedsfejl, før et menneske nogensinde ser dem. Det naturlige næste
skridt er Advanced: lade runneren selv tjekke agentens arbejde (er der en
reel kodeændring, består testene?) i stedet for at tro blindt på, at
agenten er færdig, og flytte agenten over i sin egen container på et lukket
Docker-netværk, så den slet ikke kan nå andet end modellen.

Et udestående oprydningspunkt: et GitHub-token, der tidligere i projektet
blev indsat direkte i chatten, bør stadig roteres.
