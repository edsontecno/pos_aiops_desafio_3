# auditoria-vm Specification

## Purpose

Produzir o laudo de uma VM contra o baseline do parque, para uma pessoa ler e para um pipeline decidir, sem alterar o host auditado.

## Requirements

### Requirement: One VM per execution
The tool SHALL audit exactly one VM per execution, on the operator's machine. The execution MUST receive the VM address, the SSH user, and the private key. The default baseline MUST be `docs/regras/baseline.yml`. The tool MUST NOT install an agent on the VM. The connection MUST be direct, on port 22, without a jump host.

#### Scenario: Operator points at one address
- **WHEN** the operator runs the tool with an address, a user, and a private key
- **THEN** the tool audits that VM and no other host

#### Scenario: Missing required argument
- **WHEN** the address, the user, or the private key is omitted
- **THEN** the tool exits with code 3, writes no new report, and prints which argument is missing, without a stack trace

### Requirement: Read-only session
The tool SHALL NOT install, write, or correct anything on the audited host. The tool MUST NOT elevate privileges on that host.

#### Scenario: Completed audit leaves the host unchanged
- **WHEN** an audit completes against a VM
- **THEN** that VM has no package, file, service, or key change made by the tool

### Requirement: Collected facts
The tool SHALL record the address used to connect, the hostname reported by the host, and the collection instant in UTC from the operator's clock. The inventory MUST include OS distribution and version, the running kernel version, active units distinguished as `service` or `socket`, whether swap is enabled and its size when enabled, every listening port with number, bind address, and owning process, the authorized SSH keys with each identification (the count is the number of identifications), the effective SSH root-login setting, and whether the clock is synchronized and by which mechanism.

#### Scenario: Inventory shows address and reported hostname
- **WHEN** the tool connects to an address whose hostname differs from that address
- **THEN** the report shows both the address used and the hostname the host reported

#### Scenario: Active units keep their type
- **WHEN** the host has active service units and active socket units
- **THEN** each collected unit carries its name, its type (`service` or `socket`), and its active state

### Requirement: One verdict per baseline rule
The tool SHALL judge each of the eleven baseline rules as exactly one of `conforme`, `desvio`, or `nao_verificado`. Several failing items inside one rule MUST remain a single verdict, and the found value MUST list every failing item. Severity from the baseline MUST be attached only to `desvio`.

#### Scenario: Two missing required services are one deviation
- **WHEN** more than one service required by `servicos.ativos` is absent
- **THEN** `servicos.ativos` is a single `desvio` whose found value lists every missing service

### Requirement: Operating system rules
`so.distribuicao` SHALL be `conforme` only when the distribution is `ubuntu`, with severity high on deviation. `so.versao_minima` SHALL be `conforme` when the version is greater than or equal to `22.04`, with severity high on deviation. A suffix such as a patch level MUST still satisfy `22.04`.

#### Scenario: Ubuntu 22.04.4 meets the version floor
- **WHEN** the host reports Ubuntu `22.04.4`
- **THEN** `so.distribuicao` and `so.versao_minima` are `conforme`

#### Scenario: Non-Ubuntu distribution deviates
- **WHEN** the host distribution is not Ubuntu
- **THEN** `so.distribuicao` is `desvio` with severity high

### Requirement: Kernel minimum
`kernel.versao_minima` SHALL be `conforme` when the running kernel version is greater than or equal to `6.5`. A package suffix such as `-generic` MUST NOT change the comparison. Deviation severity MUST be medium.

#### Scenario: Kernel below the floor
- **WHEN** the running kernel is `5.15.0-118-generic`
- **THEN** `kernel.versao_minima` is `desvio` with severity medium and the found value is that version string

### Requirement: Service rules
`servicos.ativos` SHALL be `conforme` only when `ssh`, `containerd`, `node_exporter`, and `chrony` are active. A baseline name without a unit suffix MUST match the `.service` unit of that name. `servicos.proibidos` SHALL be `conforme` when `telnet.socket` and `rpcbind.socket` are not among the active units. A baseline name that already includes `.service` or `.socket` MUST match by equality. An active unit outside those lists MUST NOT by itself be a deviation. Both rules have high severity on deviation.

#### Scenario: Chrony absent
- **WHEN** `chrony` is not among the active units
- **THEN** `servicos.ativos` is `desvio` with expected phrasing in the human report of `chrony ativo` and found value `ausente`

#### Scenario: Prohibited socket is active
- **WHEN** `telnet.socket` is active
- **THEN** `servicos.proibidos` is `desvio` with severity high

#### Scenario: Extra active service
- **WHEN** an active service is neither required nor prohibited by the baseline
- **THEN** that service does not create a deviation

### Requirement: Swap disabled
`swap.habilitado` SHALL be `conforme` only when swap is disabled. When swap is enabled, the found value MUST include the size, in the form `true (4G)`. Deviation severity MUST be critical.

#### Scenario: Swap enabled with a size
- **WHEN** swap is enabled with size `4G`
- **THEN** `swap.habilitado` is a critical `desvio` and the human report shows found `true (4G)`

### Requirement: Listening port rules
A public bind MUST be `0.0.0.0`, `::`, or an address that is neither loopback nor a private address. `portas_em_escuta.publicas_permitidas` SHALL be `conforme` only when every port with a public bind is in `[22]`. `portas_em_escuta.somente_rede_interna` SHALL be `conforme` when port `9100`, if listening, has no public bind. Loopback-only `9100` MUST remain `conforme` for that rule. Absent `9100` MUST NOT violate that rule. A port listed under `somente_rede_interna` MUST NOT also produce a `publicas_permitidas` deviation. Both rules have critical severity on deviation. A successfully read empty listen table MUST be treated as fact, not as `nao_verificado`.

#### Scenario: Node exporter bound on all interfaces
- **WHEN** port `9100` is listening on `0.0.0.0`
- **THEN** `portas_em_escuta.somente_rede_interna` is a critical `desvio` with expected `9100 na rede interna` and found `9100 em 0.0.0.0`, and `publicas_permitidas` does not gain a second deviation for that port

#### Scenario: Port 9100 only on loopback
- **WHEN** port `9100` listens only on loopback
- **THEN** `portas_em_escuta.somente_rede_interna` is `conforme`

#### Scenario: No listening ports
- **WHEN** the listen table is read successfully and is empty
- **THEN** the port rules are judged from that empty table and are not `nao_verificado`

### Requirement: Platform SSH keys
`chaves_ssh.emitidas_por` SHALL be `conforme` only when there is at least one authorized key and every identification indicates issuer `metacortex-platform` (the identification contains that issuer). Zero keys, a key with no identification, or an identification from another issuer MUST be a critical `desvio`. An authorized-key file the session cannot read MUST NOT be counted as a compliant key; if the rule cannot be judged because of that, it MUST be `nao_verificado`.

#### Scenario: Leftover key from another issuer
- **WHEN** an authorized key identification does not contain `metacortex-platform`
- **THEN** `chaves_ssh.emitidas_por` is a critical `desvio`

#### Scenario: No authorized keys
- **WHEN** the session reads the authorized keys and finds none
- **THEN** `chaves_ssh.emitidas_por` is a critical `desvio`

### Requirement: Effective root login
`ssh.login_de_root` SHALL be `conforme` only when the effective SSH configuration is `no`. Values `yes`, `prohibit-password`, and `forced-commands-only` MUST be `desvio` with severity high. The value written in the configuration file MUST NOT be used in place of the effective setting.

#### Scenario: Root login prohibited by password but still allowed by key
- **WHEN** the effective root-login setting is `prohibit-password`
- **THEN** `ssh.login_de_root` is `desvio` with severity high

### Requirement: Clock synchronization
`ntp.sincronizado` SHALL be `conforme` when the clock is synchronized, with medium severity on deviation. The mechanism MUST appear in the inventory and MUST NOT by itself satisfy `servicos.ativos`.

#### Scenario: Synced by systemd-timesyncd without chrony
- **WHEN** the clock is synchronized by `systemd-timesyncd` and `chrony` is not active
- **THEN** `ntp.sincronizado` is `conforme` and `servicos.ativos` is `desvio`

### Requirement: Unverified rules stay out of conforme
When a fact cannot be read, the tool SHALL mark only the rules that depend on that fact as `nao_verificado`, with a reason, and MUST continue judging the others. An unverified rule MUST appear in the human section Não verificado and in the machine `conformidade` array. It MUST NOT appear in the Conforme section and MUST NOT increment `resumo.conforme`. A permission failure MUST NOT be reported as `conforme` or as `desvio`.

#### Scenario: Root login cannot be read
- **WHEN** the session cannot read the effective root-login setting
- **THEN** `ssh.login_de_root` is `nao_verificado` with a null found value and a reason, and the other rules are still judged

#### Scenario: One failed read does not void the report
- **WHEN** the port read fails and the swap read succeeds with swap enabled
- **THEN** the port rules are `nao_verificado`, `swap.habilitado` is judged, and a report is still written

### Requirement: Human and machine reports
A completed audit SHALL write `{hostname}.json` and `{hostname}.md` in the working directory. When the hostname is missing, the file name MUST use the address. The machine report MUST follow `docs/templates/template.json`: `host`, `inventario`, `conformidade`, and `resumo`. The `conformidade` array MUST include `desvio` objects (with `severidade` of `critico`, `alto`, or `medio`) and `nao_verificado` objects (with `motivo`, null found value, and no severity). Conforme rule names MUST appear in the human Conforme section and in `resumo.conforme` only. `por_severidade` MUST count only deviations. The human report MUST follow `docs/templates/template.md`: title with hostname and address, a line with the collection minute and `baseline v{versao}`, Desvios from highest severity to lowest (`crítico`, `alto`, `médio`), Não verificado with rule and reason, and Conforme names separated by ` · `. The baseline version MUST appear on that human line and MUST NOT be added to the JSON. `resumo.conforme`, `resumo.desvio`, and `resumo.nao_verificado` MUST add up to the eleven rules.

#### Scenario: Compliant host has no deviation rows
- **WHEN** all eleven rules are `conforme`
- **THEN** `resumo.desvio` is 0, the Desvios section lists no rule, and the exit code is 0

#### Scenario: Summary matches the sections
- **WHEN** an audit completes
- **THEN** the sum of conforme, desvio, and nao_verificado counts is 11, and each desvio in the human report shows the baseline severity

### Requirement: Pipeline exit codes
The tool SHALL exit 0 when all eleven rules are `conforme`, 1 when one or more rules are `desvio` (even if another rule is `nao_verificado`), 2 when there is no `desvio` and at least one `nao_verificado`, and 3 when the VM was not audited. Codes 0, 1, and 2 MUST write the report. Code 3 MUST NOT write a new report and MUST NOT delete a report already in the directory. A deviation MUST take precedence over an unverified rule when choosing the code.

#### Scenario: Deviation and an unverified rule together
- **WHEN** the report contains at least one `desvio` and at least one `nao_verificado`
- **THEN** the exit code is 1 and both verdicts are present in the report

#### Scenario: Only unverified rules
- **WHEN** the report contains no `desvio` and at least one `nao_verificado`
- **THEN** the exit code is 2 and those rules are not listed as conforme

### Requirement: Unreachable host
An unreachable host MUST NOT be reported as conforme. Wrong address, rejected key, SSH down, an unreadable baseline, an unreadable private-key file, and a connection wait that does not finish MUST exit 3, write no new report, and print one message naming the case, without a stack trace and without the private key or its path. The tool MUST NOT wait indefinitely for the connection or for a read.

#### Scenario: SSH is down
- **WHEN** the address does not accept SSH
- **THEN** the tool exits 3, writes no new report, and the error names that SSH is unavailable, without a stack trace and without the key

#### Scenario: Key rejected
- **WHEN** the server rejects the private key
- **THEN** the tool exits 3 and the error names rejected credentials, without the key material and without the key path

#### Scenario: Unreadable baseline
- **WHEN** the baseline file is missing or unreadable
- **THEN** the tool exits 3, writes no new report, and the error states that the baseline could not be read, without a stack trace

### Requirement: Stable repeat run
With the host in the same state, a second execution SHALL return the same verdicts, the same inventory, the same order, and the same exit code. The only field that MUST change is the collection instant.

#### Scenario: Second run differs only by the instant
- **WHEN** the tool audits the same unchanged host twice
- **THEN** a diff of the two reports shows only the collection instant

### Requirement: Private key is not disclosed
The private key is a credential. The tool MUST NOT print the key material or the key file path in the report, in a log file, or in an error message. The tool MUST NOT write a log file. Errors MUST go to the error stream already filtered.

#### Scenario: Authentication failure does not reveal the key
- **WHEN** authentication fails
- **THEN** the error stream and any report do not contain the key material or the key path, and no log file is created
