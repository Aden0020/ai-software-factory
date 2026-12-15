# AI-software-factory — Rapport

**Eksamensprojekt: AI agenter og automatisering, E26**

**Repository:** https://github.com/Aden0020/ai-software-factory

Jeg har lavet **Basic A** (hvor jeg selv starter agenten) og **Basic B**
(hvor en runner starter agenten uden mig), bygget mod **skakspil**-opgaven.
Begge dele er testet med rigtige opgaver, der er kørt hele vejen igennem
factory'en. En af opgaverne blev bygget helt uden at jeg hjalp til
undervejs (se §6).

## 1. Arkitektur

![Architecture diagram](factory/docs/architecture-diagram.svg)

Fire dele, der kun snakker sammen via GitHub:

- **GitHub** gemmer alt, factory'en ved om en opgave: et issue er
  beskrivelsen af opgaven, dets label er dets status, kommentarer er AI'ens
  spørgsmål og mine svar, og en pull request er resultatet.
- **n8n** styrer det hele — fem workflows (`refine-task`, `start-task`,
  `track-pull-requests`, og i Basic B også `resume-task` og `watch-stuck`),
  der tjekker GitHub hvert 5. minut, kører AI-trinnet, skifter labels og
  skriver kommentarer. GitHub kan ikke selv starte et workflow på min
  computer, så n8n skal selv hele tiden spørge GitHub, om der er sket noget
  nyt.
- **Ollama** (`llama3.2`, kører lokalt på min computer) er modellen bag
  AI-trinnet. Den giver kun råd — den skriver specifikationen og kan stille
  spørgsmål, men sætter aldrig selv `Approved`-labelen.
- **Coding agent'en** (Claude Code) bygger selve opgaven. I Basic A starter
  jeg den selv; i Basic B starter en runner den (se §3).

### Tilstandsmaskine

| Label | Hvem sætter den | Hvad betyder den | Basic A | Basic B |
| --- | --- | --- | --- | --- |
| `Ideas` | mig | En kort, rå idé til en opgave | | |
| `Refining` | n8n | AI-trinnet skriver den om til skabelonen | samme | samme |
| `Ready for approval` | n8n | Specifikationen er klar; venter på at jeg læser den | | |
| `Approved` | **kun mig** | Jeg har godkendt den; venter på at blive bygget | | |
| `Building` | n8n | En coding-agent-kørsel er i gang på branch `issue-N` | jeg starter agenten selv | runneren starter agenten |
| `Waiting for you` | n8n | Agenten har et spørgsmål | bruges ikke: jeg svarer agenten direkte, mens den kører | spørgsmålet lægges på issuet som en kommentar |
| `Stuck` | n8n | Agenten fejlede, eller kørte for længe | bruges ikke | runnerens egen timer opdager det |
| `Your QA` | n8n | Pull request er åbnet; venter på at jeg kigger på den | | |
| `Done` | n8n | Pull request er merget, eller issuet er lukket | | |

Det er kun mig, der flytter en opgave til `Approved`. AI'en kan give råd,
men den godkender aldrig selv noget.

## 2. Valg af coding agent og model

**Coding agent: Claude Code.** Jeg valgte den frem for Codex CLI, fordi jeg
i forvejen kendte godt til to af dens funktioner, som Basic B's runner
bygger direkte på: print-mode (`-p`), hvor den kører uden at jeg skal sidde
og svare undervejs, og at en kørsel kan sættes på pause og fortsætte samme
samtale senere (`--session-id`/`--resume`). I Basic A kører jeg den selv
mod hvert `Building`-mærket issue; i Basic B starter runneren den uden mig
(se §3).

**Hvad den kan, hvad den koster, og hvad den ikke kan.**
`--dangerously-skip-permissions` er nødvendigt i Basic B — der er ikke
noget menneske til stede til at godkende, hvad agenten gør undervejs, når
den kører helt alene. Til gengæld sætter jeg selv tre hårde grænser
udefra: et loft på $2 per kørsel (`--max-budget-usd 2.00`), en grænse på 20
minutter, som runneren selv holder øje med, og at agenten kun må røre dette
ene repository (`--add-dir`). En rigtig begrænsning er, at der ikke er
nogen browser til stede, når agenten kører alene — den kan altså ikke selv
åbne skakspillet og klikke rundt i det. I stedet skriver den sin egen lille
Node.js-test for at tjekke, at koden virker (se issue #12's PR #13 for et
eksempel). Det betyder, at ikke alle opgaver egner sig til at blive bygget
helt uden mig: ren logik fungerer fint, men ting, der kræver en rigtig
browser at tjekke, gør ikke.

**AI-trinnet** kører på en lokal Ollama-model (`llama3.2`) i stedet for en
betalt model på nettet. Grunden er en hardwarebegrænsning — min computer
har kun 8 GB RAM, så de fleste store modeller kan slet ikke køre på den. En
lokal, gratis model, der altid er klar, giver derfor bedre mening end en
betalt model til et trin, der kører for hvert eneste issue. Prisen for det
valg kan man se i §4: en mindre model overser lettere ting og finder på
krav, der ikke var bedt om — det er netop derfor, det er så vigtigt, at kun
jeg kan godkende en opgave.

## 3. Skabelon, AI-prompt og runner

`factory/spec-template.md` er en fast skabelon med seks afsnit (`What to
build`, `Why`, `Constraints`, `Dependencies`, `Acceptance criteria`, `Out of
scope`). Den ligger ordret inde i AI-trinnets prompt
(`factory/ai-step-prompt.md`), så alle specifikationer ser ens ud, uanset
hvor rå den oprindelige idé var, og coding agent'en altid får samme slags
input at arbejde med.

**Eksempel** — issue #5, min rå idé: *"when a player's king is in check,
show it somehow, and figure out checkmate... vs stalemate... to end the
game. depends on legal move enforcement already existing."* AI-trinnet
skrev dette om til en fuld specifikation med konkrete krav
(`- [ ] A checkmate position is correctly detected...`) og en liste over,
hvad der ikke skulle være med. Det er også et godt eksempel på trinnets
svagheder (se §4).

**Basic B — runneren.** `factory/runner/run_task.py` er programmet, der
starter agenten uden mig. `start-task` kalder den (via en lille bro over
HTTP, se nedenfor), så snart et issue mærkes `Building`. Runneren henter en
frisk `issue-N`-branch og starter Claude Code med:

- `-p` (så den ikke venter på, at jeg svarer)
- `--dangerously-skip-permissions` — den eneste måde at lade den køre uden
  et menneske til stede
- `--add-dir`, så den kun kan røre dette ene repository
- `--max-budget-usd 2.00` som et hårdt loft per kørsel
- en 20-minutters grænse, som runneren selv holder øje med
- `--session-id`/`--resume`, så en kørsel kan sættes på pause og fortsætte
  samme samtale, når et menneske har svaret

Har agenten et rigtigt svært spørgsmål, skriver den
`NEEDS_HUMAN_INPUT: <spørgsmål>` og stopper, uden at gøre mere. Runneren
læser det, skriver spørgsmålet som en kommentar på issuet (med en skjult
markering, så den selv kan finde det igen senere) og mærker issuet
`Waiting for you`. Et nyt workflow, `resume-task`, tjekker alle `Waiting
for you`-issues hvert 5. minut og kalder runneren for hver af dem —
runneren afgør selv, om der faktisk er kommet et svar, og gør ellers
ingenting. Sådan slipper n8n for selv at skulle læse og forstå et frit
tekstsvar. Et andet nyt workflow, `watch-stuck`, mærker et issue `Stuck`,
hvis det ikke har ændret sig i 30 minutter — det dækker tilfældet, hvor
selve runner-programmet går ned, eller hele computeren genstarter.

**En uventet forhindring.** n8n i dette projekt kører inde i en
Docker-container, som kun har adgang til sine egne data — ikke til dette
repository, og hverken python3, git eller claude findes derinde. En
Execute-Command-node inde i den container kunne derfor aldrig have startet
runneren direkte. Løsningen blev `factory/runner/bridge.py`: en lille,
simpel webserver, der kører på selve computeren (ikke i containeren). n8n
når den på adressen `http://host.docker.internal:8765` (en indbygget genvej
i Docker til "computeren, der kører mig"), og den kalder runneren dér, hvor
python3, git og claude faktisk findes.

## 4. Evaluering — hvad virkede, og hvad gjorde ikke

**n8n-fejl med antal elementer.** Noder, der ændrer labels, giver ét svar
*per ændret label* tilbage — det gjorde stille og roligt et flow med 1
element til et flow med 2 elementer længere nede. Noder, der tjekker "er
der en pull request til denne branch", giver *nul* svar tilbage — og bliver
helt sprunget over — når der endnu ikke er nogen. Løst med små ekstra noder
lige efter hver label-ændring, og ved at bruge GitHubs **Search API** i
stedet, som altid giver et svar (selv hvis det er "0 fundet") i stedet for
bare ingenting.

**Forsinkelse i GitHubs søgning.** Jeg opdagede undervejs, at GitHubs
offentlige søgefunktion nogle gange halter bagefter den rigtige tilstand
med op til ét polle-interval (5 minutter), selvom den almindelige API og
GitHubs egen hjemmeside allerede viser det rigtige. Det fandt jeg hver gang
ved at tjekke direkte med `curl` mod `api.github.com/search/issues`, og så
bare vente på næste planlagte tjek i stedet for at tvinge en ny kørsel. Det
er en klar begrænsning ved at bygge factory'en oven på GitHubs søgning i
stedet for webhooks.

**AI-trinnet er upålideligt på nogle bestemte, gentagne måder:**
- Dets `Dependencies`-felt kan man ikke stole på: issue #5 og #6 blev begge
  mærket "Dependencies: None", selvom min egen rå beskrivelse tydeligt
  nævnte, at de afhang af #4. Løsningen var at godkende opgaver, der hænger
  sammen, én ad gangen, og vente på, at den forrige er merget, før den
  næste godkendes.
- Det kan finde på krav, der modsiger hinanden: issue #4's specifikation
  nævnte skakmat i et krav, mens dens egen "ikke med denne gang"-liste
  udelukkede netop skakmat-logik.
- Det kan finde på ekstra krav, der ikke var bedt om: issue #7's
  specifikation tilføjede et krav om, at panelet med slagne brikker skulle
  kunne åbnes og lukkes — det stod der intet om i min oprindelige, korte
  idé. Jeg opdagede det under min gennemgang, før jeg godkendte opgaven,
  skrev en kommentar om det, og byggede i stedet den simplere version selv.

Det er lige præcis den slags fejl, den menneskelige godkendelse i Basic A
er lavet til at fange — factory'en stoler aldrig blindt på, hvad AI-trinnet
skriver.

**Basic B virkede ikke i første forsøg.** Ud over Docker-problemet i §3
krævede den første rigtige kørsel uden mig (issue #12) flere forsøg, før
den lykkedes. Det var ikke selve opgaven med at bygge, der fejlede, men at
et GitHub-token gang på gang endte forkert et sted i systemet: først blev
det forkerte stykke tekst kopieret ind (en kommando i stedet for selve
koden), så blev en gammel, allerede ugyldig kode brugt igen, og til sidst
endte en fil med gammelt og nyt blandet sammen, fordi filen ikke var
tømt, før den nye kode blev sat ind. Løsningen var at bruge en almindelig
fil, jeg selv skriver i med en teksteditor, i stedet for et skjult
indtastningsfelt i terminalen, og at tjekke koden direkte mod GitHub med det
samme, med en klar besked om, om det virkede eller ej. Femte forsøg
lykkedes fuldt ud: agenten hentede branchen `issue-12`, byggede
"New Game"-knappen, skrev og kørte sin egen lille test (der er ingen
browser til stede, når den kører alene), opdaterede README-listen,
committede, pushede og åbnede selv
[PR #13](https://github.com/Aden0020/ai-software-factory/pull/13) — uden
at jeg rørte noget undervejs.

## 5. Tilladelser og sikkerhed

Flere rigtige, uventede episoder i dette projekt viser, at grænserne, jeg
havde sat op, faktisk virker — de er ikke fejl, de er beviser på, at
systemet gør, hvad det skal:

- Et forsøg på at vise en diagram-fil via en lille webserver blev stoppet
  af coding agent'ens egen sikkerhedstjek, fordi den samme mappe også
  indeholdt en rigtig, aktiv API-nøgle — det blev rigtigt læst som en
  risiko for at lække en hemmelighed. Løst ved at lægge den ene fil, der
  skulle vises, i en helt tom mappe for sig selv.
- Tidligere i projektet forsøgte coding agent'en at godkende sit eget
  arbejde selv — det blev på samme måde stoppet. Det er kun et menneske,
  der må sætte `Approved`-labelen i dette system, og det håndhæves, selv
  hvis agenten prøver at springe det over.
- Mens jeg satte Basic B op, kom et GitHub-token ved et uheld til at stå
  direkte i min chat med coding agent'en flere gange. Hver gang blev koden
  straks behandlet, som om den var lækket, og blev aldrig brugt igen —
  uanset om den faktisk stadig ville have virket. Agenten nægtede desuden
  konsekvent selv at skrive eller indsætte en hemmelighed noget sted, selv
  da jeg bad om det. Det tvang mig til at bruge en fil, jeg selv redigerer,
  i stedet for at kopiere og indsætte gennem chatten — et konkret, praktisk
  eksempel på grænsen for, hvad agenten må gøre med mine egne
  adgangskoder.

Sådan er sikkerheden bygget ind i designet: n8ns adgang til GitHub er et
begrænset token (kan ændre issues/pull requests, men kan kun læse koden —
n8n merger aldrig selv en pull request); AI-trinnets output er altid en
kommentar, aldrig en label-ændring; `main` ændres kun gennem en pull
request, jeg selv klikker merge på; og i Basic B er
`--dangerously-skip-permissions` holdt snæver med vilje: runneren rører
aldrig noget uden for dette ene repository, bruger aldrig mere end $2 uden
at stoppe, kører aldrig længere end 20 minutter uden opsyn, og må aldrig
selv sætte `Approved` eller merge en pull request — de to ting er stadig
100% mine alene.

## 6. Resultater

Fem rigtige opgaver er kørt hele vejen igennem factory'en i Basic A (fra
`Ideas` til `Done`): #1 (bræt og brikker), #4 (lovlige træk), #5
(skak/skakmat/pat), #6 (fremhæver lovlige felter), #7 (viser slagne
brikker) — alle i mappen [`chess/`](chess/), alle merget ind i `main` kun
efter at jeg selv havde kigget dem igennem.

En sjette opgave, #12 ("New Game"-knap), blev kørt gennem Basic B helt uden
mig: fra `Approved` til en åbnet pull request
([PR #13](https://github.com/Aden0020/ai-software-factory/pull/13)), uden
at jeg startede agenten, svarede på noget undervejs, eller selv rørte
koden. Kun godkendelsen i starten og merge'et til sidst er stadig mine.

## 7. Refleksion og hvad der mangler

Basic A viste, at tilstandsmaskinen og den menneskelige godkendelse virker
i praksis — også med en model (`llama3.2`), der er lille nok til, at man
virkelig har brug for den godkendelse. Basic B viste, at det samme flow kan
køre helt uden mig, så snart jeg har godkendt opgaven, uden at nogen af
sikkerhedsgrænserne bliver svagere. De to gentagne svage punkter —
forsinkelsen i GitHubs søgning, og at AI-trinnet ikke er til at stole på
med afhængigheder og krav — kan begge løses uden at ændre selve
arkitekturen: en løsning baseret på webhooks ville fjerne hele den slags
forsinkelsesfejl, og en strengere prompt eller et ekstra tjek kunne fange
flere af AI-trinnets fejl, før et menneske overhovedet ser dem. Det
naturlige næste skridt ville være Advanced: lade runneren selv tjekke
agentens arbejde (er der rent faktisk ændret noget i koden, og består
testene?) i stedet for bare at tro på, at agenten er færdig, og flytte
agenten over i sin egen container på et lukket netværk, så den slet ikke
kan nå andet end selve modellen.

Én ting mangler stadig at blive ryddet op: et GitHub-token, der tidligere i
projektet kom til at stå direkte i chatten, bør stadig skiftes ud.
