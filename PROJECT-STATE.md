# Estado em 28/12/2026

Implantação suspensa para avaliação. O escopo e as decisões estão no [README](README.md).

## Preparação de RPMs

Primeiro candidato de laboratório em pacote único para testar dependências antes de decidir a divisão em subpacotes. [Spec](packaging/sambahub.spec) experimental. A versão 4.25.4 é uma referência para testes. A compilação Rocky 10 ainda precisa de validação.

O [script](packaging/source.sh) baixa o arquivo oficial e verifica a assinatura do tar descompactado, a impressão digital fixada e o SHA-256 do arquivo comprimido. Testado em Debian 13. GPG rejeitou um fluxo truncado. Antes de confiar em produção, confirmar a impressão digital por canal independente e revisar avisos de segurança.

## Retomada

1. Executar manualmente a receita Rocky 10 em Actions. Se estiver em packaging/rocky10.yml, primeiro instalar em .github/workflows/rocky10.yml. Conferir dependências em CRB, opções do configure, Heimdal, caminhos Python, arquivos gerados e licenças. Não instalar no DC real.
2. Em VM Rocky 10 limpa e descartável, validar dependências geradas, conflitos com RPMs da distribuição, instalação, samba -V, samba-tool e provisionamento isolado. Preparar unidade systemd e política SELinux enforcing. Verificar diretórios de estado e permissões.
3. Para cada atualização, revisar notas, alterar Version e Release no spec e renovar source.sha256 somente após autenticar a nova distribuição. Revisar separadamente qualquer rotação de chave. Repetir testes com uma versão anterior e a candidata.
4. Objetivo para o administrador após homologação e assinatura dos RPMs — em diretório com apenas os binários aprovados, usar `dnf upgrade ./sambahub-*.x86_64.rpm`. Validar transação antes de confirmar. Testar parada e partida controladas, preservação das bases e configuração, DNS, Kerberos, DRS e restauração. Reverter apenas os binários pode não recuperar bases migradas.

Os artefatos de laboratório são temporários, sem assinatura RPM. Não há integração com a VPN, segredos, publicação de release ou instalação automática.
