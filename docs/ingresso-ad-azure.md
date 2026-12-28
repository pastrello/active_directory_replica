# Ingressar o Rocky Linux 10 como DC adicional do AD no Azure

Roteiro de laboratório • 28/12/2026 • Samba 4.25.4 candidato

**Não executar no domínio de produção nesta etapa.** O RPM ainda não foi homologado e não instala uma unidade de serviço. O ingresso cria um DC gravável, replica credenciais e pode anunciar o servidor no DNS antes de o SYSVOL estar pronto. Usar uma floresta de teste isolada, sem rotas para a produção. Não basta deixar de alterar o DHCP. Os clientes encontram DCs por registros SRV.

## Onde executar o SysvolSync

Recomendação para um único DC local — executar no Rocky, junto ao Samba, com fluxo de leitura iniciado pelo Linux. A replicação nativa DRS entre DCs continua bidirecional. A regra de sentido único se aplica aos arquivos do SYSVOL.

| Componente | Responsabilidade |
|---|---|
| DC01 Windows no Azure | Manter FSMO inicialmente. Direcionar a edição de políticas na GPMC para este DC. Fornecer SYSVOL por SMB usando seu FQDN explícito. |
| DC02 Rocky local | Samba AD DC, DNS integrado e futuro serviço SysvolSync. Conferir o diretório local e preparar cópias fora da árvore publicada. |
| Zabbix externo | Alertar por falta de sinal do DC02, idade da última sincronização válida, divergências e erros de DRS. |

Isso evita instalar um agente no Windows ou conceder a ele escrita remota no Linux. O custo é adicionar código ao DC local. Limitar o serviço a uma conta própria, sem shell ou interface web, com keytab restrito, Kerberos e SMB assinado. Usar somente leitura na origem, sem Domain Admin, sem reutilizar a conta de máquina do DC e sem ler a base privada do Samba. Testar se a conta enxerga todas as GPOs, inclusive as delegadas. Acesso negado significa falha de auditoria, nunca exclusão.

Começar apenas com auditoria. Se aprovado, separar a publicação local em um processo mínimo com escrita restrita, validação de caminhos e proteção contra links. Manter SELinux enforcing. Se houver painel administrativo, hospedá-lo fora dos DCs. O aplicativo ainda não existe.

## 1. Levantamento no Windows, somente leitura

Pressuposto — VM Windows Server com AD DS administrado pela empresa. Se for Microsoft Entra Domain Services gerenciado, interromper este procedimento. Executar no Windows PowerShell com módulos ActiveDirectory e GroupPolicy instalados.

```powershell
Import-Module ActiveDirectory
Get-ADDomain | Format-List DNSRoot,NetBIOSName,DomainMode,PDCEmulator
Get-ADForest | Format-List RootDomain,ForestMode,SchemaMaster,Sites
Get-ADObject (Get-ADRootDSE).schemaNamingContext -Properties objectVersion |
    Select-Object objectVersion
Get-ADDomainController -Filter * |
    Format-Table HostName,IPv4Address,OperatingSystem,Site,IsGlobalCatalog
Get-ADReplicationSite -Filter * | Select-Object Name
Get-ADReplicationSubnet -Filter * | Format-Table Name,Site
Get-ADReplicationSiteLink -Filter * | Format-List Name,SitesIncluded,ReplicationFrequencyInMinutes
Get-SmbShare -Name SYSVOL,NETLOGON
Get-GPO -All | Select-Object DisplayName,Id,GpoStatus
netdom query fsmo
repadmin /replsummary
dcdiag /test:Advertising /test:SysVolCheck /test:NetLogons /v
dcdiag /test:DNS /DnsBasic /v
w32tm /query /status
```

Se houver apenas um DC, a ausência de parceiros em repadmin é esperada. Resolver falhas de DNS, horário e saúde antes do ingresso. Validar versão do Windows, esquema e níveis de domínio e floresta contra a compilação escolhida. Não prosseguir com nível 2025 nesta receita. Não baixar níveis nem alterar o esquema para contornar incompatibilidades. Exigir backup de estado do sistema com restauração ensaiada.

## 2. Topologia de laboratório

Valores fictícios a substituir em todos os blocos. Domínio ad.empresa.test, NetBIOS EMPRESA, DC01 10.20.0.4 no Azure, DC02 10.30.0.10 na LAN 10.30.0.0/24. A VPN existente deve rotear nos dois sentidos sem sobreposição de redes. Usar IPs privados.

Em dssite.msc, verificar o site do Azure, criar o site LOCAL se necessário, associar a sub-rede local e garantir um link de sites com agenda ativa ligando os dois sites. Mapear também as sub-redes das estações. Não mover sub-redes existentes sem revisar o impacto.

Conferir NSG, firewall Windows, firewall local e VPN. Restringir as regras de replicação aos IPs dos DCs. Clientes precisam de regras próprias. Não expor portas à internet.

| Serviço | Portas de destino a conferir |
|---|---|
| DNS, Kerberos, LDAP/CLDAP, troca de senha | TCP e UDP 53, 88, 389, 464 |
| SMB e RPC endpoint mapper | TCP 445 e 135 |
| RPC dinâmico entre DCs | TCP 49152–65535 por padrão moderno. Confirmar faixa efetiva em cada servidor |
| Catálogo global | TCP 3268 se utilizado |
| LDAP e catálogo global com TLS | TCP 636 e 3269 se configurados |
| Horário | UDP 123 para a fonte de tempo |

## 3. Preparar a VM Rocky dedicada

Somente em VM limpa com IP estático. Os exemplos assumem uma interface de serviço, DNS integrado ao AD e sessão de root pelo console. A reaplicação do perfil pode interromper o SSH. Guardar a configuração de rede anterior. Instalar dependências antes de trocar o DNS.

```bash
dnf install bind-utils krb5-workstation chrony
systemctl enable --now chronyd
hostnamectl set-hostname dc02.ad.empresa.test
nmcli -f NAME,DEVICE connection show --active
ip -br address
ip route get 10.20.0.4
getenforce
chronyc tracking
chronyc sources -v
ss -lntup
```

Em /etc/hosts garantir uma única associação do FQDN local a 10.30.0.10, com alias dc02. Remover associações conflitantes ao loopback. Confirmar que não há outro serviço ocupando as portas do Samba. Definir o perfil conforme a saída anterior e manter a mesma sessão Bash.

```bash
PROFILE='LAN'
DOMAIN='ad.empresa.test'
REALM='AD.EMPRESA.TEST'
DC1='dc01.ad.empresa.test'
DC2='dc02.ad.empresa.test'
DNS1='10.20.0.4'
DNS2='10.30.0.10'
nmcli connection show "$PROFILE" > /root/rede-antes-do-join.txt
nmcli connection modify "$PROFILE" ipv4.ignore-auto-dns yes ipv6.ignore-auto-dns yes \
  ipv4.dns "$DNS1" ipv4.dns-search "$DOMAIN"
nmcli connection up "$PROFILE"
cat /etc/resolv.conf
getent hosts "$DC2"
dig +short "$DC1" A
dig +short SRV "_ldap._tcp.dc._msdcs.$DOMAIN"
dig +short SRV "_kerberos._tcp.$DOMAIN"
```

Parar se o endereço local, os SRV, o relógio ou a resolução do DC01 estiverem errados. Usar apenas DNS do AD. Em VM dedicada criar uma configuração Kerberos temporária, sem sobrescrever a configuração do sistema.

```bash
umask 077
export KRB5_CONFIG=$(mktemp)
cat > "$KRB5_CONFIG" <<EOF
[libdefaults]
 default_realm = $REALM
 dns_lookup_kdc = true
 rdns = false
[domain_realm]
 .$DOMAIN = $REALM
 $DOMAIN = $REALM
EOF
kinit "operador.join@$REALM"
klist
kvno "ldap/$DC1"
```

Usar conta temporária autorizada a promover DCs, sem senha na linha de comando. Um ingresso de estação comum não concede essas permissões.

## 4. Ingresso no domínio existente

Pré-requisito ainda pendente — instalar um RPM homologado com caminhos Python funcionais, serviço systemd, política SELinux e diretórios persistentes verificados. Os caminhos abaixo seguem o prefixo do spec experimental. Confirmar os caminhos reais com o pacote instalado. Nunca executar domain provision neste ingresso.

```bash
rpm -q sambahub-ad-dc
export PATH="/opt/sambahub/bin:/opt/sambahub/sbin:$PATH"
command -v samba samba-tool testparm
samba -V
samba -b
samba-tool domain join --help
systemctl list-unit-files 'samba*'
```

Confirmar que não existe configuração de outro domínio ou estado de tentativa anterior. Se o domínio exigir nível 2016, validar o parâmetro ad dc functional level da build no laboratório antes de prosseguir. Não forçar nível como tentativa de corrigir erros.

**Ponto de alteração do diretório.** Executar uma única vez, após validar as condições anteriores. Usar o mesmo terminal com ticket Kerberos válido.

```bash
samba-tool domain join "$DOMAIN" DC \
  --server="$DC1" --site=LOCAL --dns-backend=SAMBA_INTERNAL \
  --use-kerberos=required
```

Se falhar, parar e verificar metadados no Windows antes de repetir. Em caso de sucesso, conferir smb.conf, realm, nome do servidor, compartilhamentos, interfaces e encaminhadores DNS. Evitar encaminhar consultas para o próprio servidor. Integrar a configuração Kerberos gerada pelo Samba à configuração permanente da VM e validar em sessão nova.

```bash
testparm -s
kdestroy
rm -f -- "$KRB5_CONFIG"
unset KRB5_CONFIG
```

Iniciar somente a unidade AD DC homologada. Exemplo condicional, substituindo o nome pela unidade efetivamente entregue no RPM. Não iniciar smb, nmb e winbind independentes.

```bash
UNIT='sambahub-ad-dc.service'
systemctl cat "$UNIT" && systemctl enable --now "$UNIT"
systemctl status "$UNIT" --no-pager
journalctl -u "$UNIT" -n 80 --no-pager
```

## 5. Verificar DRS e DNS antes de mudar clientes

```bash
samba-tool drs showrepl
samba-tool fsmo show
samba-tool dbcheck --cross-ncs
for dns in "$DNS1" "$DNS2"; do
  dig @"$dns" +short "$DC2" A
  dig @"$dns" +short SRV "_ldap._tcp.dc._msdcs.$DOMAIN"
  dig @"$dns" +short SRV "_ldap._tcp.LOCAL._sites.dc._msdcs.$DOMAIN"
  dig @"$dns" +short SRV "_kerberos._tcp.$DOMAIN"
done
```

No Windows, validar a visão do parceiro e confirmar que as funções FSMO permaneceram onde estavam.

```powershell
repadmin /showrepl DC01
repadmin /showrepl DC02
repadmin /replsummary
Get-ADDomainController -Filter * | Format-Table HostName,Site,IPv4Address
netdom query fsmo
```

Conferir replicação do domínio, esquema, configuração e partições DNS aplicáveis nos dois sentidos. Aguardar a agenda entre sites. No laboratório, criar um grupo descartável pelo DC01 e consultar no DC02, alterar a descrição pelo DC02 e conferir no DC01 usando LDAP ou ferramentas compatíveis. Remover o grupo após o teste. Não usar dbcheck --fix automaticamente.

Quando o DNS local estiver respondendo pelas zonas AD e resolvendo nomes externos via encaminhador, colocar o próprio DC02 como DNS preferencial da VM e DC01 como alternativo.

```bash
nmcli connection modify "$PROFILE" ipv4.dns "$DNS2,$DNS1"
nmcli connection up "$PROFILE"
cat /etc/resolv.conf
```

## 6. SYSVOL e liberação do piloto

**Parar aqui enquanto não houver cópia validada do SYSVOL.** DRS saudável não garante arquivos de políticas disponíveis. Consultar diretamente os dois servidores no PowerShell.

```powershell
$dom = 'ad.empresa.test'
foreach ($dc in 'dc01.ad.empresa.test','dc02.ad.empresa.test') {
    Get-ChildItem "\\$dc\SYSVOL\$dom\Policies" -ErrorAction Stop
    Get-ChildItem "\\$dc\NETLOGON" -ErrorAction Stop
}
```

No Rocky executar `samba-tool ntacl sysvolcheck`. Isso não compara conteúdo entre servidores. Conferir por GPO o GUID, versionNumber nos dois diretórios, Version do GPT.INI, hashes e ACLs efetivas, além de scripts e arquivos fora de Policies. Proibir publicação com origem vazia, leitura incompleta ou alteração durante a cópia. Não usar sysvolreset indiscriminadamente. Testar permissões com usuários permitidos e restritos.

Somente após homologação, configurar uma estação isolada com DNS local preferencial e Azure alternativo. No CMD da estação, após novo logon:

```bat
nltest /dsgetsite
nltest /dsgetdc:ad.empresa.test /force
echo %LOGONSERVER%
gpupdate /force
gpresult /r
klist
```

Confirmar site LOCAL, DC02, políticas de usuário e computador, scripts e acesso a recursos locais. Simular interrupção apenas na rede de laboratório, sem derrubar a VPN corporativa. Usar uma conta já replicada que nunca entrou nessa estação para excluir logon em cache. Testar emissão de ticket para recurso local. Restaurar a conectividade, verificar DRS nos dois sentidos e repetir a auditoria do SYSVOL. Registrar tempos e falhas antes de decidir pela implantação.

## 7. Retirada controlada

Para DC funcional, recolocar os clientes no DNS do DC01, desfazer dependências locais, confirmar convergência das alterações, disponibilidade do DC01 e ausência de FSMO no DC02. Restaurar DNS da VM para DC01. Manter a VPN e o Samba ativos durante a despromoção. Somente se a retirada estiver aprovada, no DC02:

```bash
samba-tool domain demote --help
samba-tool domain demote --server="$DC1" -U 'EMPRESA\operador.join'
```

Após sucesso, parar e desabilitar a unidade com `systemctl disable --now "$UNIT"`. Conferir no Windows os sites, NTDS Settings, lista de DCs, DNS A/SRV/CNAME e repadmin. Se a promoção foi parcial ou o DC estiver irrecuperável, interromper o procedimento normal e avaliar limpeza de metadados no DC saudável. Não reverter snapshot, apagar bases ou remover objetos às cegas.

## Referências

- [Samba • samba-tool](https://www.samba.org/samba/docs/current/man-html/samba-tool.8.html)
- [Samba • ingresso de DC adicional](https://wiki.samba.org/index.php/Joining_a_Samba_DC_to_an_Existing_Active_Directory)
- [Samba • SYSVOL](https://wiki.samba.org/index.php/SysVol_replication_(DFS-R))
- [Microsoft • portas e serviços](https://learn.microsoft.com/pt-br/troubleshoot/windows-server/networking/service-overview-and-network-port-requirements)
- [Microsoft • localização de DCs](https://learn.microsoft.com/troubleshoot/windows-server/active-directory/optimize-dc-location-global-catalog)
