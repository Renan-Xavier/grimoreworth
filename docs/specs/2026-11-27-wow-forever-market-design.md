# Grimório de Mercado — WoW Forever (Design Spec)

## 1. Objetivo
Construir uma aplicação web de inteligência de mercado e farm para **World of Warcraft: Forever** focada 100% em **materiais e receitas de todas as 12 profissões** (Esfolamento, Herborismo, Mineração, Pesca, Couraria, Alquimia, Ferraria, Alfaiataria, Engenharia, Encantamento, Culinária e Primeiros Socorros), cruzando preços reais escaneados pelo **Auctionator** (`Auctionator.lua`) com os bancos reais de monstros, plantas, veios, taxas de drop e rotas do cliente Forever (`Polestar_Codex`, `GatherData.lua`, `Polestar_Guides`, `QuestDropRates` e `Polestar_ptBR`).

## 2. Requisitos Essenciais
1. **Sincronização em 1 Clique + Upload Manual:**
   - Localmente no PC do usuário, `GET /api/sync-wow` lê automaticamente `C:\World of Warcraft\_forever_\WTF\Account\<SUA_CONTA>\SavedVariables\Auctionator.lua` (decodificando o binário `LibCBOR` de `AUCTIONATOR_PRICE_DATABASE`) e `Syndicator.lua` / `Polestar.lua` (personagens e níveis).
   - Também suporta arrastar/selecionar qualquer arquivo `Auctionator.lua` no navegador para funcionamento offline/publicação futura na Vercel.
2. **Coleta Direta ("Sem Enrolação"):**
   - Lista materiais coletados diretamente em **1 único passo** (matar/esfolar o monstro, colher a planta, minerar o veio ou pescar o cardume), exibindo o nome do monstro/planta em `pt-BR`, nível, zona e coordenadas principais.
3. **Comparativo Direto por Hora — Coletar Bruto vs. Craftar:**
   - **Coleta Bruta (`/h`):** Unidades estimadas por hora (baseadas na densidade real dos nós ou velocidade de abate/drop do monstro) × melhor valor unitário líquido (`max(preço_AH * 0.95, preço_NPC)`).
   - **Coletar + Craftar (`/h`):** Avalia todas as receitas diretas da profissão correspondente que consomem aquele material coletado, descontando reagentes extras comprados (NPC ou AH), taxa de 5% da AH e somando o tempo de craft ao tempo de coleta para calcular o retorno real por hora se o jogador manufaturar o próprio material.
   - **Veredito por Profissão:** Responde objetivamente quais profissões estão pagando mais hoje e se profissões de criação (ex.: Couraria, Alquimia, Ferraria, Alfaiataria) estão compensando frente a vender o material bruto.
4. **Regra Estrita de Moeda (`Gold/h` vs `Silver/h`):**
   - Retorno `< 10.000` cobres/hora (`< 1 Gold/hora`) é exibido **obrigatoriamente em Prata por hora (`s/h`)** (ex.: `74s/h` ou `42s 50c/h`; se `< 100` cobres/h, `Xc/h`).
   - Retorno `>= 10.000` cobres/hora (`>= 1 Gold/hora`) é exibido em **Ouro por hora (`g/h`)** (ex.: `12,4g/h` ou `12g 40s/h`).
5. **Tooltip Inteligente de Raridade, Concorrência e Rota (Mouseover):**
   - Ao passar o mouse sobre um item/farm, exibe um tooltip detalhando:
     - **Raridade Real:** Calculada pelo total de spawns no mapa (`GatherData.lua`) ou taxa de drop (`Comum`, `Incomum`, `Raro`, `Muito Raro`).
     - **Otimização da Rota:** Calculada pela dispersão espacial dos nós/spawns na zona (`Rota Compacta / Otimizada`, `Rota Moderada`, `Rota Espalhada / Caminhada Alta`).
     - **Concorrência & Mercado:** Avalia disputa de coleta (zonas populares/endgame vs. tranquilas) e liquidez/saturação real na AH via campo `a` (quantidade ofertada no Auctionator).
     - **Alvo Direto:** Monstro exato (com `%` de drop/esfolamento e nível) ou Planta/Veio + Zona.
6. **Filtro de Nível / Perícia:**
   - Mostra todas as faixas (`Nível 1–60` / `Skill 1–300`) com filtro rápido **"Meu Nível / Minha Skill"** para destacar imediatamente o que o personagem atual já consegue coletar/craftar sem morrer.
7. **Estética Visual "Grimório de Papel" (Spellbook WoW):**
   - Inspirada diretamente na captura do Livro de Feitiços enviada pelo usuário: moldura externa de couro/madeira escura, folhas de pergaminho envelhecido com sombreamento quente nas bordas, cabeçalho serifado com linha divisória e arabesco, ícones quadrados emoldurados com cantoneiras clássicas, grade limpa em 2 colunas, abas laterais de profissões na borda direita do livro e paginação `Página X/Y` com botões de seta no canto inferior direito.

## 3. Arquitetura de Arquivos
- `scripts/extract_forever_db.py`: Extrai dados reais do cliente WoW Forever instalado em `C:\World of Warcraft\_forever_\Interface\AddOns\` para `src/data/forever-professions-db.json`.
- `src/lib/cbor.ts`: Decodificador `LibCBOR` (RFC 7049 + strings Lua escapadas) idêntico ao usado pelo Auctionator.
- `src/lib/lua-savedvars.ts`: Extrator seguro de strings Lua escapadas (`\ddd`, `\n`, `\"`, `\\`, bytes raw Latin-1/UTF-8) de `Auctionator.lua` e dados básicos de personagens.
- `src/lib/auctionator-parser.ts`: Converte `Auctionator.lua` em mapa de preços por `itemId` (último buyout, mínima/máxima, oferta disponível, idade do scan e preço de NPC).
- `src/lib/profit-engine.ts`: Calcula `g/h` e `s/h` de coleta direta vs. craft, score de raridade/rota/concorrência e ranking de profissões.
- `src/lib/money.ts`: Formatação de cobres para `g/h` vs `s/h` conforme regra de `< 1 Gold`.
- `src/app/api/sync-wow/route.ts`: Endpoint local que lê `Auctionator.lua` e `Syndicator.lua` da pasta WTF do usuário.
- `src/components/SpellbookMarket.tsx`, `src/components/ItemTooltip.tsx`, `src/components/ProfessionVerdictPanel.tsx`: Interface interativa estilo Grimório de Papel.
