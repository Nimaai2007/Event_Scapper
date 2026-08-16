$ErrorActionPreference = "Stop"
Write-Host "Fetching latest Temporal CLI release..."
$latest = (Invoke-RestMethod "https://api.github.com/repos/temporalio/cli/releases/latest")
$asset = $latest.assets | Where-Object { $_.name -match "windows_amd64" -and $_.name -match "\.zip$" }
$downloadUrl = $asset.browser_download_url

Write-Host "Downloading Temporal CLI from $downloadUrl..."
Invoke-WebRequest -Uri $downloadUrl -OutFile "temporal_cli.zip"

Write-Host "Extracting..."
Expand-Archive -Path "temporal_cli.zip" -DestinationPath "temporal_cli_extracted" -Force
Move-Item -Path "temporal_cli_extracted\temporal.exe" -Destination ".venv\Scripts\temporal.exe" -Force

Write-Host "Cleaning up..."
Remove-Item -Path "temporal_cli.zip" -Force
Remove-Item -Path "temporal_cli_extracted" -Recurse -Force

Write-Host "Done! Testing installation:"
temporal version
