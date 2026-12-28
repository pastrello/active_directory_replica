# Active Directory Replica • SambaHub

Estudo de um controlador de domínio adicional Samba em Rocky Linux 10 x86_64, ligado ao Windows Server no Azure pela VPN existente. SambaHub é o nome provisório.

**Decisão pendente** — avaliar o impacto das quedas da VPN, a latência de autenticação, os serviços locais que dependem do AD e o custo de proteger e manter outro DC gravável. A implantação está em pausa.

## Trabalho independente do domínio

Prioridade atual em 28/12/2026 — preparar RPMs próprios a partir de fontes oficiais do Samba. Compilar fora do DC, testar instalação e atualização em VM descartável e entregar os pacotes juntos para uma única transação DNF. Sem atualização automática de produção.

## Se a réplica for aprovada

1. Confirmar AD DS autogerenciado, versões, níveis funcionais, esquema, saúde da replicação, DNS, horário e sites/sub-redes. Manter FSMO no Windows inicialmente.
2. Homologar ingresso, autenticação sem VPN e convergência após reconexão em laboratório isolado. Proteger a VM como infraestrutura de identidade e testar restauração de backup independente.
3. Avaliar SysvolSync em Rust. Começar em modo de auditoria, comparando GUIDs, versionNumber no AD dos dois DCs, GPT.INI, conteúdo e permissões. Centralizar edição no Windows. Testar scripts, ACLs delegadas e aplicação real de GPO antes de liberar clientes.
4. Para sincronização Windows → Samba, preparar arquivos fora da árvore publicada, revalidar versões, preservar histórico e bloquear publicação em caso de divergência, origem vazia, exclusão em massa ou falha de VPN. Monitorar pelo Zabbix.

Nenhuma credencial, cópia de SYSVOL ou dado real do domínio deve entrar neste repositório.

[Estado atual e roteiro para retomar os testes de RPM](PROJECT-STATE.md)

[Guia de laboratório — ingresso no AD do Azure, SysvolSync e retirada do DC](docs/ingresso-ad-azure.md)
