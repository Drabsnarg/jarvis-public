# Manual Jarvis host acceptance check, with qwen3:8b already loaded.
param([ValidateSet(1, 2)][int]$Parallel = 1)
$ErrorActionPreference = 'Stop'
if ([Environment]::GetEnvironmentVariable('OLLAMA_KEEP_ALIVE','User') -ne '24h' -or
    [Environment]::GetEnvironmentVariable('OLLAMA_NUM_PARALLEL','User') -ne [string]$Parallel) {
    throw 'The Jarvis host Ollama settings are not applied'
}
$model = (Invoke-RestMethod http://127.0.0.1:11434/api/ps).models | Where-Object name -eq 'qwen3:8b'
if (!$model -or ([DateTimeOffset]::Parse($model.expires_at) - [DateTimeOffset]::Now).TotalHours -lt 23) {
    throw 'qwen3:8b does not have the configured residency'
}
