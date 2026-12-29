# Claude for Open Source (`claude-for-oss`) — Strategiaopas

Tämä opas kokoaa ajantasaiset vaatimukset Anthropicin **Claude for Open Source** -ohjelmaan (`https://claude.com/contact-sales/claude-for-oss`), joka myöntää hyväksytyille avoimen lähdekoodin ylläpitäjille **6 kuukauden ilmaisen Claude Ultra -tilauksen** (arvo ~$1,200).

> [!IMPORTANT]
> **Rehellinen tilannekuva:** Pelkkä juuri eilen luotu uusi GitHub-repo ei yksinään vielä täytä ohjelman kriteerejä. Anthropic tarkistaa hakemukset manuaalisesti/automaattisesti ja suodattaa pois keinotekoiset tähdet, ostetut lataukset sekä "AI-slop"-projektit. Oikea tapa päästä mukaan on rakentaa aidosti hyödyllinen työkalu (`action-trim`) **JA** suunnata kasvu suoraan alle listattuihin mitattaviin polkuihin.

---

## 1. Perusvaatimukset (kaikille hakijoille pakolliset)
Tarkista nämä ennen hakemuksen lähettämistä:
- [ ] Olet yksityishenkilö (vähintään 18-vuotias) tuetussa maassa (Suomi on tuettu).
- [ ] **GitHub-tilisi on vähintään 2 vuotta vanha.**
- [ ] Sinulla on julkista avoimen lähdekoodin aktiivisuutta **viimeisen 90 päivän ajalta** (commitit, PR:t, julkaisut, issue-triage).
- [ ] Projektillasi on OSI-hyväksytty lisenssi (**MIT**, sisältyy jo tähän pohjaan).

---

## 2. Kvalifiointipolut (riittää, että täytät YHDEN!)

Anthropic hyväksyy hakijoita usean eri polun kautta. Alla realistisimmat järjestyksessä nopeimmasta haastavimpaan:

### Polku A (Usein NOPEIN yksittäiselle kehittäjälle): 20+ ulkopuolista kontribuuttoria 12 kk sisällä
- **Kriteeri:** Ylläpitämässäsi julkisessa repossa on vähintään **20 eri ulkopuolista kehittäjää**, joilla on mergetty PR viimeisen 12 kuukauden aikana.
- **Miksi `action-trim` sopii tähän täydellisesti:**
  - Jokainen uusi sääntö (`AT009`, `AT010`, …) on yksi siisti 60–100 rivin Python-tiedosto + 1 testi.
  - Julkaisun jälkeen luo heti 10–15 selkeää `good first issue` -tikettiä uusista säännöistä (Rust-cache, Bun-cache, Docker Buildx, Android Gradle, Flutter, Terraform, Go, Ruby jne.).
  - Mainosta projektia *Hacktoberfest*-henkisesti, Redditissä (`r/Python`, `r/devops`, `r/opensource`) ja Hacker Newsissa (`Show HN`). Yhden uuden säännön lisääminen on täydellinen 30 minuutin PR kehittäjille!

### Polku B (Suora rinnakkaispolku): 100+ mergettyä PR:ää muiden julkisiin repoihin 12 kk sisällä
- **Kriteeri:** Olet tehnyt vähintään **100 mergettyä pull requestia** muiden omistamiin julkisiin repoihin viimeisen 12 kk aikana.
- **Miten `action-trim` auttaa tässäkin (eettisesti, EI spämmiä!):**
  - Kun käytät aktiivisesti muita OSS-projekteja, aja `action-trim` niiden `.github/workflows/`-tiedostoihin.
  - Jos löydät oikean bugisen tai selvästi tuhlaavan CI-asetuksen (esim. `AT004` tuplalaukaisu tai puuttuva `timeout-minutes` projektissa, jossa avoimia CI-issueita), lähetä **huolellinen, ihmisen kirjoittama, projektin ohjeita noudattava PR** — älä koskaan massaspämmää botilla!

### Polku C: 500+ riippuvaista repoa TAI 200 000+ kuukausittaista PyPI-latausta
- **Kriteeri:** Projektillasi on 500+ riippuvaista GitHub-repoa (GitHub Dependency Graph) tai 200k+ kk-latausta PyPI:ssä/npm:ssä.
- **Miten `action-trim` kasvaa tähän:**
  - Julkaise `action.yml` **GitHub Actions Marketplaceen** -> jokainen repo, joka lisää `uses: <sinä>/action-trim@v1`, kasvattaa riippuvuusgraafia.
  - Julkaise `action-trim` **PyPI:hin** -> CI-putket ja `pre-commit`-hookit ajavat `uvx action-trim` / `pip install action-trim` satoja kertoja päivässä tiimeissä.

### Polku D: Ecosystem Impact Track (Harkinnanvarainen)
- Jos projektisi jää hieman alle kovien lukurajojen, mutta sillä on todistettavaa vaikutusta avoimen lähdekoodin ekosysteemiin (esim. käytössä useissa tunnetuissa OSS-projekteissa, julkaistu empiirinen CI-tuhlausraportti, aktiivinen yhteisö), voit hakea vapaamuotoisella perustelulla.

---

## 3. 30 päivän julkaisu- ja kasvusuunnitelma

1. **Päivä 1 (Clauden kanssa):**
   - Avaa `action-trim` Claude Codessa (`claude`).
   - Aja `/finish-mvp` -> Claude toteuttaa säännöt `AT009`–`AT012` ja `.action-trim.toml`-tuen sekä varmistaa 100 % testit.
   - Aja `/publish-github` -> Claude korvaa placeholderit, luo julkisen repon (`gh`), tagaa `v0.1.0` & `v1` ja tekee GitHub Releasen.
2. **Päivä 2:**
   - Klikkaa GitHub Releasessa **"Publish to GitHub Marketplace"**.
   - Julkaise PyPI:hin (`uv build && uv publish` tai PyPI Trusted Publishing).
   - Luo 8–10 `good first issue` -tikettiä (`oss-growth`-skillillä).
3. **Päivä 3–7 (Ensimmäinen aalto tähtiä ja käyttäjiä):**
   - Skannaa lokaalisti (read-only!) 50 suosittua julkista repoa ja kokoa aito data-artikkeli: *"We audited 50 popular GitHub repos' Actions workflows with zero-dep Python — here's how much CI time is wasted"*.
   - Julkaise `Show HN` (Hacker News), `r/devops`, `r/Python`, `r/github` ja LinkedIn/X.
4. **Viikot 2–4:**
   - Reagoi nopeasti ensimmäisiin issueihin ja PR:iin (nopea maintainer-vaste saa ihmiset palaamaan ja suosittelemaan työkalua!).
   - Julkaise `v0.2.0` yhteisön uusilla säännöillä ja seuraa mittareita (dependent repos, PyPI downloads, unique external contributors).
5. **Kun yksi kriteeri täyttyy (tai vahva Ecosystem Impact on koossa):**
   - Tee hakemus osoitteessa: `https://claude.com/contact-sales/claude-for-oss`
