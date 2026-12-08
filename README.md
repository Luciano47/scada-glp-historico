# SCADA Didático GLP — com Registro Histórico

SCADA educacional de planta de GLP em Python/Tkinter com histórico em SQLite: grava amostras dos 4 tanques a cada segundo, registra eventos e alarmes, consulta o histórico na tela e exporta para CSV. Não se conecta a equipamentos reais.

## Como rodar

```bash
python3 scada_glp_historico.py
```

Precisa de ambiente com tela (Tkinter). O banco `historico_glp.db` é criado automaticamente na mesma pasta.

## Correções nesta versão

- **O programa nem abria:** a abertura chamava um método que não existe (`_tick` em vez de `tick`) e quebrava na largada. Corrigido — testado abrindo a janela e gravando amostras no banco
- **O registro de alarmes quebrava no primeiro ciclo:** o código usava dois nomes diferentes para a mesma variável de controle (`last_alarm_set` na criação e `last_alarm_state` no uso). Unificado
- **O compressor virtual não tinha como ser ligado:** aparecia na tabela sempre "DESLIGADO", sem nenhum botão. Agora tem botão de ligar/desligar, com registro em eventos

## Estrutura

- `scada_glp_historico.py` — programa completo (classe `HistoricoGLP`)
- `historico_glp.db` — banco SQLite criado ao rodar (amostras e eventos)
