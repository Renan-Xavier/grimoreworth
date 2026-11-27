# Grimório de Mercado WoW Forever — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir um site estilo Grimório/Pergaminho do WoW que lê os dados reais do Auctionator e do cliente WoW Forever para comparar o retorno por hora (`g/h` e `s/h`) de coleta direta vs. craft em todas as 12 profissões, indicando monstros/plantas, raridade, disputa e qualidade de rota.

**Architecture:** Aplicação Next.js (App Router, TypeScript) com banco estático extraído diretamente dos addons de dados do WoW Forever (`Polestar_Codex`, `GatherData.lua`, `Polestar_Guides`, `Polestar_ptBR`), decodificador isomórfico `LibCBOR` para `Auctionator.lua` (via rota `/api/sync-wow` local em 1 clique ou upload no navegador) e motor puro de rentabilidade testado via `node --test`.

**Tech Stack:** Next.js 15, React 19, TypeScript, CSS customizado (tema Pergaminho/Spellbook), Node.js `node:test`, Python 3.14 (script de extração offline).

**Spec:** `docs/specs/2026-11-27-wow-forever-market-design.md`

## Global Constraints
- Valores `< 10000` cobres/hora (`< 1g/h`) devem exibir obrigatoriamente em Prata por hora (`s/h`), e `>= 10000` cobres/hora em Ouro por hora (`g/h`).
- Coleta direta deve priorizar farms de 1 passo (monstro para matar/esfolar, planta, veio ou cardume), sem cadeias longas obrigatórias.
- Nunca gravar nem alterar nenhum arquivo dentro de `C:\World of Warcraft\_forever_` (acesso 100% somente-leitura).
- Interface em Português (`pt-BR`) fiel à estética de papel/pergaminho do Livro de Feitiços do WoW.

## Review Focus
1. Strings Lua em `Auctionator.lua` contêm escapes decimais de 1 a 3 dígitos (`\000`, `\10`, `\r`, `\"`, `\\`) misturados com bytes UTF-8/raw do `LibCBOR`: o desescapador deve reconstruir os bytes exatos sem corromper offsets do CBOR.
2. Chaves de equipamentos no Auctionator usam prefixo `"gr:<itemId>:<suffix>"` enquanto materiais usam `"<itemId>"`: o parser deve indexar ambos pelo `itemId` numérico mantendo o menor preço válido.
3. Itens sem preço na AH (nunca listados no scan) não devem quebrar o cálculo nem inventar lucro infinito: devem cair para preço de NPC quando existir ou sinalizar `"Sem oferta na AH"`.
4. Receitas cujo custo de reagentes extras (ex.: fios/frascos de NPC ou secundários na AH) supera o valor de venda devem mostrar lucro negativo/prejuízo real e recomendar `"Vender Bruto"` em vez de mascarar prejuízo.
5. Valores baixos como `850` cobres/hora (`8s 50c/h`) ou `0` cobres/hora nunca podem aparecer como `0.08g/h`.

---

### Task 1: Extração do Banco Real de Profissões do WoW Forever
**Files:**
- Create: `scripts/extract_forever_db.py`
- Create: `src/types/market.ts`
- Create: `src/data/forever-professions-db.json`

- [ ] Extrair as 12 profissões, traduções `pt-BR`, nós de coleta (`GatherData.lua` com contagem de spots e dispersão espacial por zona), monstros de esfolamento/drops (`Polestar_Guides` + `Polestar_Codex`) e receitas diretas (guias + receitas clássicas/endgame do Forever).
- [ ] Validar o JSON gerado verificando presença das 12 profissões, nomes `pt-BR` e métricas de raridade/rota.

### Task 2: Decodificador Lua + LibCBOR do Auctionator e Formatação de Moeda
**Files:**
- Create: `src/lib/money.ts`
- Create: `src/lib/cbor.ts`
- Create: `src/lib/lua-savedvars.ts`
- Create: `src/lib/auctionator-parser.ts`
- Test: `tests/auctionator-and-money.test.mts`

- [ ] Escrever testes cobrindo `formatRatePerHour` (`< 1g` -> `s/h`, `>= 1g` -> `g/h`), escapes Lua + `decodeCBOR`, chaves `"gr:..."` e leitura real do `Auctionator.lua` instalado.
- [ ] Implementar os módulos e rodar `node --experimental-strip-types --test tests/auctionator-and-money.test.mts`.

### Task 3: Motor de Rentabilidade (Coleta Direta vs. Craft + Raridade/Rota/Disputa)
**Files:**
- Create: `src/lib/profit-engine.ts`
- Test: `tests/profit-engine.test.mts`

- [ ] Escrever testes para cálculo de `gatherCopperPerHour`, `craftCopperPerHour` usando o mesmo material (descontando 5% da AH e reagentes extras), recomendação `"Vender Bruto"` vs `"Craftar"`, filtro de nível/skill e ranking de profissões (incluindo avaliação real de Couraria e demais profissões).
- [ ] Implementar `src/lib/profit-engine.ts` e verificar aprovação de todos os testes.

### Task 4: Endpoint Local de Sincronização (`/api/sync-wow`) + UI Grimório de Papel
**Files:**
- Create: `src/app/api/sync-wow/route.ts`
- Create: `src/app/globals.css`
- Create: `src/app/layout.tsx`
- Create: `src/app/page.tsx`
- Create: `src/components/SpellbookMarket.tsx`
- Create: `src/components/ItemTooltip.tsx`
- Create: `src/components/ProfessionVerdictPanel.tsx`

- [ ] Implementar `/api/sync-wow` lendo `Auctionator.lua` e `Syndicator.lua` em modo somente-leitura.
- [ ] Construir o Grimório interativo com textura de papel/pergaminho, abas laterais das 12 profissões + Ranking Geral, cartões em 2 colunas com ícones emoldurados, comparativo lado a lado Coleta vs. Craft (`s/h` e `g/h`), tooltip rico no mouseover e paginação estilo livro (`Página X/Y`).

### Task 5: Build e Verificação End-to-End no Navegador
- [ ] Rodar suíte completa de testes (`npm test`) e build de produção (`npm run build`).
- [ ] Subir servidor local, acionar sincronização real com `Auctionator.lua` da `PvP Horde` e inspecionar visualmente páginas, filtros, paginação e tooltips no navegador.
