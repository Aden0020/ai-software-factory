# Eksamensprojekt: AI-agenter og automatisering, E26

**Repository:** https://github.com/Aden0020/ai-software-factory

I dette projekt har jeg lavet Basic A og Basic B med udgangspunkt i et skakspil. I Basic A starter jeg selv agenten, mens en runner starter agenten automatisk i Basic B. Jeg har testet begge løsninger med rigtige opgaver, som jeg har kørt hele vejen igennem factory'en.

## 1. Arkitektur

![Arkitekturdiagram](factory/docs/architecture-diagram.svg)

Systemet består af fire dele, som arbejder sammen med GitHub. De fire dele er GitHub, n8n, Ollama og coding-agenten.

GitHub er stedet, hvor alt bliver gemt. Her er et issue selve beskrivelsen af opgaven, og dets label viser, hvor langt opgaven er kommet. Kommentarerne bruges til spørgsmål fra AI'en og mine svar, mens en pull request viser resultatet af coding-agentens arbejde.

n8n styrer hele processen gennem fem workflows. De hedder Refine Task, Start Task, Track Pull Requests, og i Basic B bruges også Resume Task og Watch Stuck. Workflowsene tjekker GitHub hvert femte minut, kører de forskellige AI-trin, ændrer labels og skriver kommentarer.

GitHub kan ikke selv starte et workflow på min computer. Derfor skal n8n hele tiden spørge GitHub, om der er sket noget nyt. Det betyder også, at der kan gå lidt tid, fra en ændring sker, til systemet opdager den.

Ollama kører lokalt på min computer. Det er her, AI-modellen ligger. Den hjælper med at forbedre opgavebeskrivelser, skrive specifikationer og stille spørgsmål, hvis noget er uklart. Den kan dog aldrig selv sætte Approved-labelen.

Coding-agenten står for at bygge selve opgaven. I Basic A starter jeg den selv, mens den i Basic B bliver startet af en runner.

### Tilstandsmaskine

Systemet bruger forskellige labels på GitHub til at holde styr på, hvor langt hver opgave er kommet.

| Label | Hvem sætter den? | Hvad betyder den? | Basic A | Basic B |
| --- | --- | --- | --- | --- |
| Ideas | Mig | En kort og rå idé til en opgave. | Samme | Samme |
| Refining | n8n | AI-trinnet skriver idéen om til skabelonen. | Samme | Samme |
| Ready for approval | n8n | Specifikationen er klar og venter på min gennemgang. | Samme | Samme |
| Approved | Kun mig | Jeg har godkendt opgaven, og den er klar til at blive bygget. | Samme | Samme |
| Building | n8n | Coding-agenten er i gang på en branch med navnet issue-N. | Jeg starter agenten selv. | Runneren starter agenten. |
| Waiting for you | n8n | Agenten har et spørgsmål, som kræver et svar. | Bruges ikke. Jeg svarer agenten direkte. | Spørgsmålet skrives som en kommentar på issuet. |
| Stuck | n8n | Agenten er fejlet eller har brugt for lang tid. | Bruges ikke. | Runnerens timer opdager det. |
| Your QA | n8n | Der er åbnet en pull request, som jeg skal gennemgå. | Samme | Samme |
| Done | n8n | Pull requesten er merget, eller issuet er lukket. | Samme | Samme |

Det er kun mig, der kan flytte en opgave til Approved. AI'en må gerne komme med forslag og stille spørgsmål, men den må aldrig selv godkende en opgave. På den måde har jeg altid kontrol over, hvad der bliver sendt videre til coding-agenten.

## 2. Valg af coding-agent og model

Jeg har valgt Claude Code som coding-agent, fordi jeg allerede havde gode erfaringer med den og kendte dens funktioner.

Det var især relevant i forhold til Basic B, fordi runneren bruger Claude Codes print mode. Det betyder, at agenten kan arbejde uden at vente på, at jeg svarer undervejs. Det er også muligt at sætte en kørsel på pause og senere fortsætte i den samme samtale.

I Basic A starter jeg selv agenten, hver gang en opgave skal bygges. I Basic B er det runneren, der starter den automatisk.

Til AI-trinnet har jeg valgt Ollama med en lokal model i stedet for en betalt model på nettet. Min computer har kun 8 GB RAM, så de fleste større modeller kan ikke køre ordentligt på den. Derfor giver det bedre mening at bruge en mindre, gratis model, som altid er klar, når der skal behandles et nyt issue.

Der er dog også nogle ulemper ved at bruge en mindre model. Den kan lettere overse ting eller finde på krav, som jeg ikke har bedt om. Det har jeg også oplevet under projektet. Derfor er det vigtigt, at AI'en ikke selv kan godkende sine egne specifikationer. Det er netop her, den menneskelige godkendelse kommer ind.

## 3. Skabelon, AI-prompt og runner

Jeg har lavet en fast skabelon i `factory/spec-template.md`. Den består af seks afsnit: What to build, Why, Constraints, Dependencies, Acceptance criteria og Out of scope.

Skabelonen ligger også direkte i AI-trinnets prompt i `factory/ai-step-prompt.md`. Det betyder, at alle opgaver bliver skrevet på samme måde, selvom den oprindelige idé kun er en kort beskrivelse. På den måde får coding-agenten altid et mere ensartet input.

Et eksempel er issue #5. Min oprindelige idé var: *"When a player's king is in check, show it somehow, and figure out checkmate... vs stalemate... to end the game. Depends on legal move enforcement already existing."*

AI-trinnet skrev idéen om til en mere detaljeret specifikation med konkrete krav, blandt andet at skakmat skulle kunne registreres korrekt. Den lavede også en liste over, hvad der ikke skulle med i opgaven.

Det viser, hvordan AI-trinnet kan hjælpe med at gøre en kort idé mere brugbar. Men det viser også nogle af de problemer, der kan opstå, hvilket jeg kommer ind på i afsnit 4.

### Basic B – Runneren

I Basic B har jeg lavet `factory/runner/run_task.py`. Det er programmet, der starter coding-agenten uden, at jeg selv behøver at gøre det.

Når et issue får labelen Building, kalder Start Task-workflowet runneren gennem en lille HTTP-forbindelse. Runneren henter en ny branch med navnet issue-N og starter Claude Code med følgende indstillinger:

- `-p`, så agenten kører i print mode og ikke venter på mine svar.
- `--dangerously-skip-permissions`, så agenten kan arbejde uden løbende godkendelser.
- `--add-dir`, så agenten kun arbejder i det relevante repository.
- `--max-budget-usd 2.00`, som sætter et loft på 2 USD per kørsel.
- En tidsgrænse på 20 minutter, som runneren selv holder øje med.
- `--session-id` og `--resume`, så en kørsel kan sættes på pause og fortsættes senere i samme samtale.

Hvis agenten får et spørgsmål, som den ikke selv kan løse, skriver den `NEEDS_HUMAN_INPUT: <spørgsmål>` og stopper.

Runneren finder derefter spørgsmålet og skriver det som en kommentar på GitHub-issuet. Samtidig ændres labelen til Waiting for you. Kommentaren har en skjult markering, så runneren senere kan finde den igen.

Jeg har også lavet et workflow, der hedder Resume Task. Det tjekker alle issues med labelen Waiting for you hvert femte minut og kalder runneren igen. Runneren undersøger selv, om der er kommet et svar. Hvis der ikke er, gør den ikke noget.

På den måde behøver n8n ikke selv at læse og forstå de svar, jeg skriver.

Derudover har jeg lavet workflowet Watch Stuck. Det holder øje med, om et issue har ændret sig inden for 30 minutter. Hvis der ikke sker noget, bliver issuet markeret som Stuck. Det er blandt andet nyttigt, hvis runner-programmet går ned, eller computeren genstarter.

### En udfordring med Docker

Under udviklingen stødte jeg på et problem med Docker. n8n kører nemlig inde i en Docker-container, som kun har adgang til sine egne filer. Den kan ikke se mit repository på computeren, og der er heller ikke installeret Python, Git eller Claude Code inde i containeren.

Det betød, at jeg ikke bare kunne bruge en Execute Command-node i n8n til at starte runneren.

Jeg løste det ved at lave `factory/runner/bridge.py`. Det er en lille webserver, som kører direkte på min computer uden for Docker-containeren.

n8n kan kontakte den gennem adressen `http://host.docker.internal:8765`. Det er en adresse i Docker, som gør det muligt for containeren at kontakte computeren, den kører på.

Når n8n sender en besked til bridge-serveren, kan den starte runneren lokalt. På den måde bliver Python, Git og Claude Code kørt på min egen computer, hvor programmerne faktisk er installeret.

## 4. Evaluering – hvad virkede, og hvad gjorde ikke

Under projektet har jeg haft flere problemer, som jeg har været nødt til at løse. Nogle af dem skyldtes n8n og GitHub, mens andre handlede om AI-modellens begrænsninger.

### Problemer med n8n

En af de første udfordringer var, hvordan n8n håndterer antallet af elementer mellem de forskellige noder.

Når en node ændrer labels på GitHub, får den et svar for hver label, der bliver ændret. Det betød, at et workflow, som startede med ét element, pludselig kunne have to elementer længere nede i flowet.

Et andet problem opstod, når en node skulle undersøge, om der fandtes en pull request til en bestemt branch. Hvis der ikke var nogen pull request endnu, returnerede noden ingenting. Derfor blev de næste noder sprunget over.

Jeg løste det ved at sætte nogle ekstra noder ind efter labelændringerne. Jeg ændrede også søgningen, så jeg brugte GitHubs Search API i stedet. Den giver altid et svar tilbage, også selvom der ikke bliver fundet noget. Det gjorde workflowsene mere stabile.

### Forsinkelse i GitHubs søgning

Jeg opdagede også, at GitHubs søgefunktion nogle gange er forsinket i forhold til den faktiske status.

Der kunne gå op til fem minutter, før søgningen viste en ændring, selvom den almindelige API og GitHubs hjemmeside allerede viste den rigtige status.

Jeg fandt ud af det ved at bruge curl direkte mod `api.github.com/search/issues` og sammenligne resultaterne.

Når jeg kunne se, at det bare var søgningen, der var forsinket, ventede jeg på næste automatiske kontrol i stedet for at starte processen igen.

Det er en af ulemperne ved at bruge polling i stedet for webhooks, fordi systemet ikke får besked med det samme, når der sker noget på GitHub.

### Problemer med AI-trinnet

AI-trinnet har også vist sig at have nogle svagheder, som går igen.

Dependencies-feltet er ikke altid korrekt. Issue #5 og #6 blev begge skrevet med Dependencies: None, selvom jeg i mine oprindelige beskrivelser havde skrevet, at de var afhængige af issue #4. Derfor valgte jeg at godkende opgaver, der afhænger af hinanden, én ad gangen. Jeg venter på, at den første opgave er merget, før jeg godkender den næste.

AI'en kan også finde på krav, der modsiger hinanden. I issue #4 stod der eksempelvis skakmat i et af kravene, mens det samtidig stod under Out of scope, at skakmat-logik ikke skulle være med.

Den kan også tilføje ekstra funktioner, som jeg ikke har bedt om. I issue #7 tilføjede AI'en eksempelvis et krav om, at panelet med slagne brikker skulle kunne åbnes og lukkes. Det stod ikke i min oprindelige idé. Jeg opdagede det, da jeg gennemgik specifikationen, og valgte derfor at holde mig til en simplere løsning.

Det er netop derfor, det er vigtigt, at jeg selv skal godkende opgaverne. Hvis jeg bare lod AI'en bestemme, kunne coding-agenten ende med at bygge noget andet, end jeg egentlig havde tænkt mig.

### Problemer med Basic B

Basic B virkede ikke i første forsøg. Ud over Docker-problemet krævede den første rigtige kørsel uden mig, issue #12, flere forsøg, før det lykkedes.

Problemet var ikke selve opgaven, men håndteringen af GitHub-tokenet.

Først kom jeg til at kopiere den forkerte tekst ind. Det var en kommando i stedet for selve koden. Derefter blev en gammel og ugyldig kode brugt igen. Til sidst blev gammelt og nyt indhold blandet sammen, fordi filen ikke blev tømt, inden den nye kode blev sat ind.

Jeg løste det ved at bruge en almindelig fil, som jeg selv redigerede i en teksteditor, i stedet for et skjult indtastningsfelt i terminalen. Jeg begyndte også at kontrollere koden direkte mod GitHub med det samme, så jeg kunne se, om det virkede.

På det femte forsøg lykkedes det hele.

Agenten hentede branchen issue-12, byggede knappen New Game, skrev og kørte sin egen lille test, opdaterede README-listen, lavede et commit, pushede ændringerne og oprettede selv [PR #13](https://github.com/Aden0020/ai-software-factory/pull/13).

Der var ikke nogen browser til rådighed under kørslen, så agenten kunne ikke teste spillet i en browser. Den kunne dog skrive og køre sin egen test.

Det var første gang, hele processen fungerede uden, at jeg skulle starte agenten eller hjælpe den undervejs.

## 5. Tilladelser og sikkerhed

Under projektet har jeg oplevet flere situationer, hvor systemets sikkerhed har haft betydning. Det har vist mig, at de begrænsninger, jeg har sat op, faktisk virker i praksis.

Et eksempel var, da jeg forsøgte at vise en diagramfil gennem en lille webserver. Coding-agenten stoppede forsøget, fordi den samme mappe også indeholdt en aktiv API-nøgle. Den vurderede, at der var risiko for at lække en hemmelighed. Jeg løste det ved at flytte den fil, der skulle vises, over i en separat og tom mappe.

Et andet eksempel var, da coding-agenten tidligere i projektet forsøgte at godkende sit eget arbejde. Det blev også stoppet. Det er kun mig, der må sætte Approved-labelen, og systemet sørger for, at agenten ikke selv kan gøre det.

Jeg oplevede også problemer med GitHub-tokenet under opsætningen af Basic B. Tokenet kom ved en fejl til at stå direkte i chatten med coding-agenten flere gange. Hver gang blev det behandlet som lækket og blev derfor ikke brugt igen. Agenten ville heller ikke selv skrive eller indsætte hemmeligheder, selvom jeg bad den om det.

Det betød, at jeg blev nødt til at bruge en almindelig fil, som jeg selv redigerede, i stedet for at håndtere tokenet gennem chatten.

Sikkerheden er også bygget ind i selve systemet. n8n bruger et begrænset GitHub-token, som kan ændre issues og pull requests, men kun kan læse koden. n8n kan derfor ikke selv merge en pull request.

AI-trinnet skriver kun kommentarer og kan ikke selv ændre godkendelsesstatus. Ændringer i main sker kun gennem en pull request, som jeg selv skal gennemgå og merge.

I Basic B bruger jeg `--dangerously-skip-permissions`, så agenten kan arbejde automatisk uden, at jeg skal godkende hver enkelt handling. Derfor har jeg også sat nogle begrænsninger op:

- Runneren arbejder kun i dette repository.
- Der er et maksimalt budget på 2 USD per kørsel.
- En kørsel må højst tage 20 minutter.
- Agenten kan ikke selv sætte Approved-labelen.
- Agenten kan ikke selv merge en pull request.

Det betyder, at selvom agenten får lov til at arbejde mere selvstændigt i Basic B, er det stadig mig, der har kontrollen over godkendelse og merge.

## 6. Resultater

Jeg har kørt fem rigtige opgaver hele vejen igennem factory'en i Basic A, fra Ideas til Done.

De fem opgaver var:

| Issue | Opgave |
| --- | --- |
| #1 | Skakbræt og brikker |
| #4 | Lovlige træk |
| #5 | Skak, skakmat og pat |
| #6 | Fremhævelse af lovlige felter |
| #7 | Visning af slagne brikker |

Alle opgaverne ligger i mappen `chess`. De er blevet merget ind i main, efter at jeg selv har gennemgået deres pull requests.

Jeg har også kørt en sjette opgave, issue #12, gennem Basic B. Den handlede om at lave en New Game-knap.

Her gik opgaven fra Approved til en færdig pull request ([PR #13](https://github.com/Aden0020/ai-software-factory/pull/13)), uden at jeg selv startede agenten, svarede på spørgsmål eller ændrede i koden undervejs.

Det viser, at Basic B kan gennemføre selve byggeprocessen automatisk. Jeg skal stadig godkende opgaven i starten og gennemgå og merge resultatet til sidst, men selve arbejdet bliver udført uden min hjælp.

## 7. Refleksion og hvad der mangler

Basic A har vist, at tilstandsmaskinen og den menneskelige godkendelse fungerer i praksis. Det gælder også med en mindre model som llama3.2, hvor man ikke altid kan regne med, at alle detaljer bliver forstået korrekt.

Basic B har vist, at det samme system kan arbejde uden mig, efter at jeg har godkendt opgaven. Samtidig har jeg kunnet beholde de samme sikkerhedsbegrænsninger.

Der er dog stadig nogle ting, som kan forbedres.

Det første problem er forsinkelsen i GitHubs søgefunktion. Det ville være bedre at bruge webhooks, så n8n får besked med det samme, når der sker en ændring, i stedet for at skulle tjekke hvert femte minut.

Det andet problem er AI-trinnet, som ikke altid er god nok til at forstå afhængigheder og skrive korrekte krav. Her kunne jeg arbejde videre med prompten eller tilføje et ekstra kontroltrin, der gennemgår specifikationen, inden den bliver sendt videre til mig.

Det næste naturlige skridt ville være at arbejde videre med Advanced. Her kunne runneren selv kontrollere coding-agentens arbejde i stedet for bare at stole på, at den er færdig. Den kunne eksempelvis undersøge, om der faktisk er ændret noget i koden, og om testene består.

En anden forbedring ville være at flytte coding-agenten over i sin egen container på et lukket netværk. På den måde ville den være mere isoleret og kun have adgang til det, den har brug for.

Der er også en sidste ting, jeg mangler at få gjort. Et GitHub-token kom tidligere i projektet til at stå direkte i chatten, og det skal stadig skiftes ud.

Alt i alt har projektet vist mig, at det er muligt at automatisere en stor del af arbejdet med AI-agenter, samtidig med at man beholder kontrollen over de vigtige beslutninger. Basic A fungerer som en løsning, hvor jeg selv starter agenten, mens Basic B viser, at selve byggeprocessen også kan automatiseres. Begge løsninger har fungeret med rigtige opgaver i mit skakprojekt.
