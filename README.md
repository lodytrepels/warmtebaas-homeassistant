# WarmteBaas voor Home Assistant

Koppel Home Assistant met WarmteBaas, de regelaar voor vloerverwarming met een warmtepomp. Je ziet en bedient de temperatuur per ruimte vanuit Home Assistant.

## Installeren

1. In Home Assistant: **Instellingen > Marketplace**, rechtsboven **Toevoegen via link**.
2. Plak `https://github.com/lodytrepels/warmtebaas-homeassistant` en kies **Installeren**.
3. Home Assistant vindt WarmteBaas daarna vanzelf onder **Instellingen > Apparaten en diensten** (bij "Ontdekt"). Staat het er niet, kies dan **Integratie toevoegen > WarmteBaas** en vul het adres van WarmteBaas in, bijvoorbeeld `http://192.168.1.20:8484`.
4. Maak in het dashboard van WarmteBaas een koppelcode: **Instellingen > Configuratie > Home Assistant > Koppelcode maken**. Vul de code in Home Assistant in. De code is tien minuten geldig en werkt één keer.

## Wat Home Assistant mag

Home Assistant krijgt een eigen toegang met alleen het recht om te bedienen (tijdelijke temperaturen per ruimte, programma hervatten, modusvoorkeur en pauze) en om sensormetingen aan te leveren. Instellingen van WarmteBaas kan Home Assistant niet wijzigen. Elke wijziging gaat via WarmteBaas, die zijn eigen veiligheidsregels toepast. Intrekken kan in het dashboard van WarmteBaas.

## Sensoren delen met WarmteBaas

Heb je temperatuur- of vochtsensoren in Home Assistant, dan kan WarmteBaas daarop regelen.

1. Kies in Home Assistant bij de WarmteBaas-integratie **Configureren** en selecteer de sensoren die je wilt delen. Home Assistant stuurt hun metingen bij elke verandering en elke 5 minuten.
2. Koppel ze in het dashboard van WarmteBaas aan een ruimte of de technische ruimte: **Instellingen > Configuratie > Sensoren uit Home Assistant**.

WarmteBaas waarschuwt als een sensor een uur niets meldt en gebruikt hem na twee uur niet meer. Was Home Assistant al gekoppeld vóór versie 0.3.0? Koppel dan opnieuw met een nieuwe koppelcode om sensoren te kunnen delen.

## Entiteiten

- Een thermostaat per ruimte (temperatuur en tijdelijk doel).
- Modusvoorkeur (automatisch, verwarmen, koelen), pauze en "programma hervatten".
- Tapwatertemperaturen en systeemmodus (alleen lezen).

Deze repository bevat alleen de koppeling. Wijzigingen worden gemaakt in de hoofdrepository van WarmteBaas en hier gepubliceerd.
