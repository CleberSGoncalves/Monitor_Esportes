<#
.SYNOPSIS
    Guia de Integração e Módulo PowerShell para Manipulação de Ocorrências e Listas no NOVO Portal Google.
    Destinado a: Cássio Esteves e Vinícius Dias (Suporte Captação - IBOPE)

.DESCRIPTION
    100% Desconectado do SharePoint / Microsoft.
    Comunica-se exclusivamente com a API REST nativa do Google (Google Apps Script Web App / Google Sheets API).
    Permite criar, consultar e atualizar ocorrências no Painel de Ocorrências e na Programação de Streaming.

.NOTES
    Para obter a URL da API Web do Portal Google:
    1. Abra a planilha do Google de 'Suporte Captação'.
    2. Acesse Extensões > Apps Script.
    3. Clique em 'Implantar' > 'Gerenciar implantações' e copie a URL do Web App (termina em /exec).
#>

[CmdletBinding()]
param()

# URL base oficial do Web App Google Apps Script (Portal Suporte Captação)
$script:GoogleApiEndpoint = "https://script.google.com/macros/s/AKfycbxzWKi1dNiGUiF15Ysl_69Pe2dt2vUpe1UBQ9xadPenmnsH68VOk6W1ZMwhRQkRpkBX/exec"

function Get-GoogleOcorrencias {
    <#
    .SYNOPSIS
        Consulta ocorrências no novo Painel de Ocorrências do Google Portal.
    .EXAMPLE
        Get-GoogleOcorrencias -Status "Em andamento"
    #>
    param(
        [string]$Status = "",
        [string]$HostNome = "",
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $url = "$Endpoint`?resource=ocorrencias"
    if (-not [string]::IsNullOrWhiteSpace($Status)) {
        $url += "&status=" + [System.Uri]::EscapeDataString($Status)
    }
    if (-not [string]::IsNullOrWhiteSpace($HostNome)) {
        $url += "&host=" + [System.Uri]::EscapeDataString($HostNome)
    }

    Write-Host "[API GOOGLE] Consultando ocorrências em: $url" -ForegroundColor Cyan
    try {
        $response = Invoke-RestMethod -Uri $url -Method Get -ContentType "application/json; charset=utf-8"
        return $response
    } catch {
        Write-Error "Falha ao consultar API Google: $_"
        return $null
    }
}

function New-GoogleOcorrencia {
    <#
    .SYNOPSIS
        Cria uma nova ocorrência no Painel de Ocorrências do Portal Google.
    .EXAMPLE
        New-GoogleOcorrencia -Host "Montes Claros / BRMG-MCL-TDT" -CS "01, 02" -Veiculo "SBT" -Equipamento "ATRIA" -TipoProblema "Sem sinal" -Acoes "Reiniciado decoder remotamente."
    #>
    param(
        [Parameter(Mandatory=$true)]
        [string]$Host,

        [Parameter(Mandatory=$true)]
        [string]$CS = "01",

        [Parameter(Mandatory=$true)]
        [string]$Veiculo = "Todos",

        [Parameter(Mandatory=$true)]
        [string]$Equipamento = "ATRIA",

        [Parameter(Mandatory=$true)]
        [string]$TipoProblema = "Sem sinal",

        [string]$Acoes = "Em análise pela equipe de Captação",
        [string]$Status = "Em andamento",
        [string]$AreaResponsavel = "N1",
        [string]$Redmine = "",
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $payload = @{
        "resource"         = "ocorrencias"
        "action"           = "insert"
        "item"             = @{
            "Status"           = $Status
            "Host"             = $Host
            "CS"               = $CS
            "Veiculo"          = $Veiculo
            "Equipamento"      = $Equipamento
            "TipoProblema"     = $TipoProblema
            "EmRecuperacao"    = "Não"
            "GravacaoStreaming"= "Não"
            "InformarOperacao" = $true
            "AcoesExecutadas"  = $Acoes
            "AreaResponsavel"  = $AreaResponsavel
            "Redmine"          = $Redmine
            "Criado"           = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssZ")
        }
    }

    $jsonBody = $payload | ConvertTo-Json -Depth 5
    Write-Host "[API GOOGLE] Enviando nova ocorrência para o Portal..." -ForegroundColor Cyan

    try {
        $response = Invoke-RestMethod -Uri $Endpoint -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($jsonBody))
        Write-Host "✅ Ocorrência registrada com sucesso no Google! ID retornado: $($response.id)" -ForegroundColor Green
        return $response
    } catch {
        Write-Error "❌ Falha ao registrar ocorrência na API Google: $_"
        return $null
    }
}

function Update-GoogleOcorrencia {
    <#
    .SYNOPSIS
        Atualiza o status ou ações de uma ocorrência existente no Portal Google.
    #>
    param(
        [Parameter(Mandatory=$true)]
        [string]$Id,

        [string]$NovoStatus = "Concluído",
        [string]$NovasAcoes = "Normalizado após intervenção técnica.",
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $payload = @{
        "resource" = "ocorrencias"
        "action"   = "update"
        "id"       = $Id
        "item"     = @{
            "Status"          = $NovoStatus
            "AcoesExecutadas" = $NovasAcoes
            "Modificado"      = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssZ")
        }
    }

    $jsonBody = $payload | ConvertTo-Json -Depth 5
    Write-Host "[API GOOGLE] Atualizando ocorrência ID $Id..." -ForegroundColor Cyan

    try {
        $response = Invoke-RestMethod -Uri $Endpoint -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($jsonBody))
        Write-Host "✅ Ocorrência ID $Id atualizada com sucesso!" -ForegroundColor Green
        return $response
    } catch {
        Write-Error "❌ Falha ao atualizar ocorrência: $_"
        return $null
    }
}

function Get-GoogleRedmine {
    <#
    .SYNOPSIS
        Consulta chamados da aba Redmine (47 colunas PascalCase) no Portal Google / Sheets.
    #>
    param(
        [string]$Redmine = "",
        [string]$Status = "",
        [string]$Praca = "",
        [string]$MesReferencia = "",
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $url = "$Endpoint`?resource=redmine"
    if (-not [string]::IsNullOrWhiteSpace($Redmine)) {
        $url += "&redmine=" + [System.Uri]::EscapeDataString($Redmine.TrimStart('#'))
    }
    if (-not [string]::IsNullOrWhiteSpace($Status)) {
        $url += "&status=" + [System.Uri]::EscapeDataString($Status)
    }
    if (-not [string]::IsNullOrWhiteSpace($Praca)) {
        $url += "&praca=" + [System.Uri]::EscapeDataString($Praca)
    }
    if (-not [string]::IsNullOrWhiteSpace($MesReferencia)) {
        $url += "&mes=" + [System.Uri]::EscapeDataString($MesReferencia)
    }

    Write-Host "[API GOOGLE REDMINE] Consultando chamados em: $url" -ForegroundColor Cyan
    try {
        return Invoke-RestMethod -Uri $url -Method Get -ContentType "application/json; charset=utf-8"
    } catch {
        Write-Error "❌ Falha ao consultar lista Redmine no Google: $_"
        return $null
    }
}

function Sync-GoogleRedmineItem {
    <#
    .SYNOPSIS
        Insere ou atualiza (Upsert por #Redmine) um ou mais chamados usando o catálogo oficial de 47 colunas PascalCase.
    .EXAMPLE
        Sync-GoogleRedmineItem -Redmine "9876" -Praca "Ji-Paraná" -Veiculo "SBT" -TituloTarefa "Ji-Paraná - SBT - Imagem travando" -RedmineStatus "Novo" -Projeto "Coleta e CQ"
    #>
    param(
        [Parameter(Mandatory=$true)]
        [string]$Redmine,

        [string]$Praca = "",
        [string]$Veiculo = "Todos",
        [string]$TituloTarefa = "",
        [string]$RedmineStatus = "Novo",
        [string]$AreaRequisitante = "Controle Qualidade(CQ)",
        [string]$TecnicoResponsavel = "",
        [string]$Autor = "",
        [string]$Projeto = "Coleta e CQ",
        [string]$DataInicio = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ"),
        [string]$DataFim = "",
        [string]$LiderHoraAlocacao = "",
        [string]$DataPrevisao = "",
        [string]$DataEncerramento = "",
        [string]$EnvioEquipamento = "Nao",
        [string]$Atualizacao = (Get-Date).ToString("dd/MM/yyyy HH:mm"),
        [string]$TarefaReaberta = "",
        [double]$HorasUteis = 0,
        [string]$TarefasRelacionadas = "",
        [string]$HorasSegundaFase = "",
        [string]$MesReferencia = "",
        [string]$AnoReferencia = (Get-Date).ToString("yyyy"),
        [bool]$ViolacaoSLA48h = $false,
        [string]$StatusPrazo48h = "",
        [string]$PrazoSLA24h = "",
        [bool]$ViolacaoSLAPendente = $false,
        [string]$StatusPrazoPendente = "",
        [string]$DataEntradaPendente = "",
        [string]$DataSaidaPendente = "",
        [string]$Trigger = "PowerShell",
        [string]$Match = "",
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $mesesPt = @("Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro")
    if ([string]::IsNullOrWhiteSpace($MesReferencia)) {
        $MesReferencia = $mesesPt[(Get-Date).Month - 1]
    }

    $nowIso = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $itemPayload = [ordered]@{
        "Indicadores de Prazos e Etapa" = "Timeline de Tarefas"
        "Praca"                         = $Praca
        "Veiculo"                       = $Veiculo
        "Redmine"                       = $Redmine.TrimStart('#')
        "DataInicio"                    = $DataInicio
        "DataFim"                       = $DataFim
        "LiderHoraAlocacao"             = $LiderHoraAlocacao
        "TituloTarefa"                  = $TituloTarefa
        "RedmineStatus"                 = $RedmineStatus
        "AreaRequisitante"              = $AreaRequisitante
        "DataPrevisao"                  = $DataPrevisao
        "TecnicoResponsavel"            = $TecnicoResponsavel
        "Autor"                         = $Autor
        "EnvioEquipamento"              = $EnvioEquipamento
        "Atualizacao"                   = $Atualizacao
        "TarefaReaberta"                = $TarefaReaberta
        "DataEncerramento"              = $DataEncerramento
        "HorasUteis"                    = $HorasUteis
        "TarefasRelacionadas"           = $TarefasRelacionadas
        "Projeto"                       = $Projeto
        "HorasSegundaFase"              = $HorasSegundaFase
        "Logo"                          = $Veiculo
        "MesReferencia"                 = $MesReferencia
        "AnoReferencia"                 = $AnoReferencia
        "ViolacaoSLA48h"                = $ViolacaoSLA48h
        "StatusPrazo48h"                = $StatusPrazo48h
        "PrazoSLA24h"                   = $PrazoSLA24h
        "UltimaInteracaoTecnico"        = $nowIso
        "DataEntradaPendente"           = $DataEntradaPendente
        "StatusPrazoPendente"           = $StatusPrazoPendente
        "ViolacaoSLAPendente"           = $ViolacaoSLAPendente
        "DataSaidaPendente"             = $DataSaidaPendente
        "Trigger"                       = $Trigger
        "Match"                         = $Match
        "AtualizacaoDataAuxiliar"       = $nowIso
        "Modificado"                    = $nowIso
        "Criado"                        = $DataInicio
        "Criado por"                    = $Autor
        "Modificado por"                = $Autor
    }

    $payload = @{
        "resource" = "redmine"
        "action"   = "upsert"
        "item"     = $itemPayload
    }

    $jsonBody = $payload | ConvertTo-Json -Depth 6
    Write-Host "[API GOOGLE REDMINE] Enviando Upsert do chamado #$($itemPayload.Redmine)..." -ForegroundColor Cyan

    try {
        $response = Invoke-RestMethod -Uri $Endpoint -Method Post -ContentType "application/json; charset=utf-8" -Body ([System.Text.Encoding]::UTF8.GetBytes($jsonBody))
        Write-Host "✅ Redmine #$($itemPayload.Redmine) sincronizado (inserted=$($response.inserted), updated=$($response.updated))" -ForegroundColor Green
        return $response
    } catch {
        Write-Error "❌ Falha ao sincronizar Redmine #$($itemPayload.Redmine): $_"
        return $null
    }
}

function Invoke-RedmineToGoogleSync {
    <#
    .SYNOPSIS
        Lê chamados diretamente da API JSON do Redmine interno (http://10.1.0.39/redmine)
        e alimenta a lista Redmine no Google via Apps Script REST (47 colunas PascalCase).
    #>
    param(
        [string]$RedmineBaseUrl = "http://10.1.0.39/redmine",
        [Parameter(Mandatory=$true)]
        [string]$RedmineApiKey,
        [int]$Limit = 25,
        [string]$Endpoint = $script:GoogleApiEndpoint
    )

    $headers = @{ "X-Redmine-API-Key" = $RedmineApiKey }
    $issuesUrl = "$RedmineBaseUrl/issues.json?status_id=*&sort=updated_on:desc&limit=$Limit"
    $res = Invoke-RestMethod -Uri $issuesUrl -Headers $headers -Method Get

    foreach ($issue in $res.issues) {
        $cf = @{}
        if ($issue.custom_fields) {
            foreach ($f in $issue.custom_fields) { $cf[$f.name] = $f.value }
        }
        $pracaVal = if ($cf["Praca"]) { $cf["Praca"] } elseif ($cf["Praça"]) { $cf["Praça"] } else { "" }
        $veicVal  = if ($cf["Veiculo"]) { $cf["Veiculo"] } elseif ($cf["Veículo"]) { $cf["Veículo"] } else { "Todos" }
        $areaVal  = if ($cf["AreaRequisitante"]) { $cf["AreaRequisitante"] } elseif ($cf["Área Requisitante"]) { $cf["Área Requisitante"] } else { "" }
        $respVal  = if ($issue.assigned_to -and $issue.assigned_to.name) { [string]$issue.assigned_to.name } else { "" }
        $authVal  = if ($issue.author -and $issue.author.name) { [string]$issue.author.name } else { "" }
        $prevVal  = if ($issue.due_date) { [string]$issue.due_date } else { "" }
        $closVal  = if ($issue.closed_on) { [string]$issue.closed_on } else { "" }
        $projVal  = if ($issue.project -and $issue.project.name) { [string]$issue.project.name } else { "" }
        $statVal  = if ($issue.status -and $issue.status.name) { [string]$issue.status.name } else { "Novo" }

        Sync-GoogleRedmineItem `
            -Redmine ([string]$issue.id) `
            -Praca $pracaVal `
            -Veiculo $veicVal `
            -TituloTarefa ([string]$issue.subject) `
            -RedmineStatus $statVal `
            -AreaRequisitante $areaVal `
            -TecnicoResponsavel $respVal `
            -Autor $authVal `
            -Projeto $projVal `
            -DataInicio ([string]$issue.created_on) `
            -DataPrevisao $prevVal `
            -DataEncerramento $closVal `
            -Endpoint $Endpoint
    }
}

# Exemplos de uso interativo (descomente para testar):
<#
# 1. Consultar chamados Redmine sincronizados no Google
Get-GoogleRedmine -MesReferencia "Dezembro" | Format-Table Redmine, MesReferencia, Praca, Veiculo, RedmineStatus, TecnicoResponsavel

# 2. Alimentar/atualizar chamado Redmine manualmente via PowerShell
Sync-GoogleRedmineItem -Redmine "9876" -Praca "Ji-Paraná" -Veiculo "SBT" -TituloTarefa "Ji -Paraná - SBT - Imagem travando/pixelizada" -RedmineStatus "Novo" -Projeto "Coleta e CQ"

# 3. Sincronização automática direta do servidor Redmine (10.1.0.39) -> Google
Invoke-RedmineToGoogleSync -RedmineApiKey "SUA_CHAVE_API_DO_REDMINE" -Limit 50
#>
