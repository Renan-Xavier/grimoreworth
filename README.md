<p align="center">
  <img src="public/wow-forever-crest.png" alt="World of Warcraft Forever" width="160" />
</p>

<h1 align="center">Grimoreworth</h1>
<p align="center">
  <strong>Grimório de Mercado para Profissões · Profession Market Grimoire (WoW Forever)</strong>
</p>

<p align="center">
  🇧🇷 Português (PT-BR) &nbsp;|&nbsp; 🇺🇸 English (EN)
</p>

---

## 🇧🇷 Sobre o Projeto (PT-BR)

O **Grimoreworth** é um grimório interativo de inteligência de mercado para todas as **12 profissões** do **World of Warcraft: Forever**, lendo diretamente os preços reais do seu servidor gravados pelo addon **Auctionator** (`Auctionator.lua`).

### Principais Recursos
- **Executável Portátil Único (`Grimoreworth.exe` — ~1 MB):** Baixe um único `.exe` na aba [**Releases**](../../releases), dê dois cliques e ele abre direto no seu navegador padrão — sem instalar Node.js nem abrir terminal.
- **Coleta Direta ("Sem Enrolação"):** Mostra exatamente qual **monstro matar/esfolar**, **planta colher**, **minério extrair** ou **cardume pescar**, junto com o mapa e faixa de nível.
- **Coletar Bruto vs. Craftar (`/h`):** Calcula lado a lado quanto você ganha por hora apenas vendendo o material bruto vs. transformando o mesmo material em itens de profissão (com ícones reais de Ouro, Prata e Cobre do WoW).
- **Tooltip de Campo:** Avalia raridade real dos spawns, compactação da rota e concorrência/liquidez na Casa de Leilões.
- **100% Bilíngue (`PT-BR` / `EN`):** Alterne o idioma a qualquer momento pelo botão de bandeira no canto superior direito.

### Como Usar (`Grimoreworth.exe`)
1. Certifique-se de usar o addon **Auctionator** no seu WoW Forever.
2. No jogo, vá até a **Casa de Leilões (Auction House)**, rode o **Scan Completo** do Auctionator e digite `/reload` (ou deslogue) para o jogo gravar os preços no disco.
3. Baixe e abra o **`Grimoreworth.exe`** em [**Releases**](../../releases).
4. Selecione o seu arquivo `Auctionator.lua` em:
   ```text
   C:\World of Warcraft\_forever_\WTF\Account\<SUA_CONTA>\SavedVariables\Auctionator.lua
   ```
   *(Se o WoW Forever estiver instalado no mesmo PC, o `Grimoreworth.exe` também oferece carregamento direto em 1 clique!)*

---

## 🇺🇸 About the Project (EN)

**Grimoreworth** is an interactive Spellbook-styled market intelligence tool covering all **12 professions** in **World of Warcraft: Forever**, powered by real Auction House scan data from the **Auctionator** addon (`Auctionator.lua`).

### Key Features
- **Single-File Portable Windows App (`Grimoreworth.exe` — ~1 MB):** Download `Grimoreworth.exe` from [**Releases**](../../releases) and double-click to open directly in your default browser — zero Node.js or runtime installation required on Windows 10/11.
- **Zero-Hassle Direct Gathering:** Pinpoints the exact monster to kill/skin, herb to pick, vein to mine, or school to fish, with zone coordinates and level brackets.
- **Raw Gathering vs. Crafting (`/h`):** Side-by-side hourly return comparison using classic 3D WoW Gold, Silver, and Copper coin icons.
- **Field Diagnostics Tooltip:** Evaluates node spawn rarity, loop compactness, and live Auction House supply/competition.
- **Bilingual (`PT-BR` / `EN`):** Instant language toggle via the top-right flag button.

---

## 🛠️ Desenvolvimento / Building from Source

```bash
npm install
npm test          # Roda a suíte de testes automatizados
npm run dev       # Inicia em http://localhost:3040
npm run build:exe # Gera dist/Grimoreworth.exe autônomo para Windows
```
