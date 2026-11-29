# Mass Effect 3: Special Edition (Wii U) — Tradução PT-BR

Tradução completa para **Português Brasileiro (pt-BR)** de ***Mass Effect 3: Special Edition*** para **Nintendo Wii U** (compatível com Aroma + SDCafiine).

> **Aviso legal:** Este projeto é uma tradução feita por fãs, sem fins lucrativos. O repositório contém apenas ferramentas, documentação e dados textuais de tradução — **nenhum arquivo original protegido por direitos autorais do jogo está incluído**.

---

## Compatibilidade e Cobertura

| Item | Detalhe |
| --- | --- |
| **Jogo** | *Mass Effect™ 3 Special Edition* (Nintendo Wii U) |
| **Região / Código** | EUR / PAL (`WUP-P-AMEP`) |
| **Title ID** | `000500001010F500` |
| **Strings únicas traduzidas** | **46.039 / 46.039 (100%)** |
| **Entradas ativas verificadas** | **62.832** traduzidas de **63.927** entradas ativas |
| **Arquivos no patch final** | **32 arquivos** (`20` `.tlk` + `12` `WiiUTOC.bin`) |

### Conteúdo coberto
- **Jogo Base**: `BioGame/CookedWiiU/BIOGame_INT.tlk`
- **DLCs**:
  - `DLC_CON_DH1` (From Ashes / Genesis 2 / Shared)
  - `DLC_CON_END` (Extended Cut)
  - `DLC_CON_GUN01` (Firefight Pack)
  - `DLC_CON_MP1`, `DLC_CON_MP2`, `DLC_CON_MP3` (Expansões Multiplayer)
  - `DLC_CON_PRO1`, `DLC_CON_PRO2`, `DLC_CON_PRO3` (Pacotes promocionais)
  - `DLC_HEN_PR` (From Ashes - Javik)
  - `DLC_WiiU_TLK` (Strings exclusivas de Wii U / GamePad)
  - `DLC_Shared_INT.tlk` (nos 8 DLCs que utilizam o arquivo compartilhado)

---

## Instalação no Wii U (Aroma + SDCafiine)

1. Baixe o arquivo **`ME3_WiiU_PTBR_v1.0.0_SDCafiine.zip`** na aba [**Releases**](../../releases).
2. Extraia o conteúdo do `.zip` diretamente na **raiz do cartão SD** do seu Wii U.
   A estrutura final no cartão deve ficar exatamente assim:
   ```text
   sd:/wiiu/sdcafiine/000500001010F500/ME3_PTBR/content/...
   ```
3. Inicie o Wii U com **Aroma** e o plugin **SDCafiine** habilitado.
4. Abra *Mass Effect 3: Special Edition* (se solicitado pelo SDCafiine, selecione o modpack `ME3_PTBR`).

> **Nota sobre o título no repositório:** Caso você utilize a versão americana (`USA`), verifique o Title ID correspondente da sua cópia antes de renomear a pasta dentro de `wiiu/sdcafiine/`. Este patch foi compilado e verificado a partir da versão `WUP-P-AMEP` (`000500001010F500`).

---

## Estrutura do Repositório e Workspace Local

No GitHub são versionados apenas a documentação, os scripts em Python e os arquivos JSON da tradução:

```text
.
├── .gitignore
├── README.md
└── traducao/
    ├── tools/
    │   ├── tlk_tool.py            # Leitura, escrita e verificação Huffman Big-Endian (.tlk)
    │   ├── toc_tool.py            # Atualização e validação de tamanho/SHA-1 em WiiUTOC.bin
    │   ├── token_validator.py     # Extração, sanitização BMP e validação de tokens do motor
    │   ├── extract_strings.py     # Extração das strings únicas e empacotamento em lotes
    │   ├── translate_workflow.py  # Workflow de tradução em lotes com controle de cota
    │   ├── build_patch.py         # Compila os 20 .tlk e 12 WiiUTOC.bin em patch/
    │   └── verify_patch.py        # Verificação ponta a ponta dos .tlk, WiiUTOC.bin e tokens
    └── work/
        ├── unique_strings.json    # 46.039 strings únicas extraídas em inglês
        └── translations_cache.json# 46.039 traduções validadas em pt-BR
```

Diretórios locais ignorados pelo `.gitignore` (não enviados ao GitHub):
- `jogo_wup/` — Dump encriptado WUP/NUS (`.app`, `.h3`, `title.cert`, `title.tik`, `title.tmd`)
- `decriptado/` — Jogo decriptado (`code/`, `content/`, `meta/`) usado como base para compilação
- `patch/` — Saída compilada pronta para SDCafiine
- `dist/` — Pacote `.zip` gerado para Release

---

## Compilando e Verificando Localmente

Pré-requisito: **Python 3.10+** e os arquivos decriptados do jogo posicionados em `decriptado/content/`.

1. **Compilar o patch SDCafiine** (a partir da raiz do projeto):
   ```powershell
   python traducao\tools\build_patch.py
   ```
   Saída esperada: `DONE: Built 20 patched TLK files and 12 patched WiiUTOC.bin files.` em `patch/wiiu/sdcafiine/000500001010F500/ME3_PTBR/content/`.

2. **Executar verificação ponta a ponta**:
   ```powershell
   python traducao\tools\verify_patch.py
   ```
   Valida cabeçalhos TLK, contagem de registros, preservação de tokens (`<CUSTOM0>`, `<font>`, `{INTERRUPT}`, `%s`, `$123`, etc.), caracteres BMP válidos, além de conferir tamanhos e hashes SHA-1 de todas as entradas modificadas e inalteradas nos 12 arquivos `WiiUTOC.bin`.
   Saída esperada: `ALL PATCH VERIFICATIONS PASSED OK`.

---

## Glossário Principal Adotado

| Termo Original | Tradução PT-BR |
| --- | --- |
| Commander Shepard | Comandante Shepard |
| Reapers / Reaper | Ceifadores / Ceifador |
| Mass Relay | Relé de Massa |
| Citadel | Cidadela |
| Normandy | Normandy |
| Spectre | Espectro |
| Systems Alliance / Alliance | Aliança dos Sistemas / Aliança |
| Illusive Man | Homem Ilusório |
| Crucible / Catalyst | Crisol / Catalisador |
| Biotics / Biotic | Bióticos / Biótico |
| Omni-tool | Omniferramenta |
| Squadmate | Companheiro de esquadrão |
| Power Wheel | Roda de Poderes |
| Paragon / Renegade | Exemplar / Renegado |
| Prothean / Collectors | Proteano / Coletores |
| War Assets / Galactic Readiness | Recursos de Guerra / Prontidão Galáctica |
| GamePad / Touch Screen | GamePad / Tela Tátil |
