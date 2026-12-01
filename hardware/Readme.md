# KiCad 10 et Codex avec le serveur MCP

Cette procédure configure KiCAD-MCP-Server sous Windows 11 pour lire le schéma de la station météo depuis Codex.

## 1. Installer le serveur

Vérifier que KiCad 10, Git, Node.js et npm sont installés. Dans PowerShell, vérifier que le Python fourni par KiCad charge le module pcbnew. Adapter le chemin si KiCad est installé ailleurs.

```powershell
git --version
node --version
npm.cmd --version

$kicadBin = "$env:USERPROFILE\AppData\Local\Programs\KiCad\10.0\bin"
& "$kicadBin\python.exe" -c "import pcbnew; print(pcbnew.GetBuildVersion())"
```

Cloner la branche stable dans un dossier dédié et lancer le script Windows.

```powershell
$mcpRoot = "$env:USERPROFILE\MCP"
New-Item -ItemType Directory -Force -Path $mcpRoot | Out-Null
Set-Location $mcpRoot
git clone --branch stable https://github.com/mixelpixx/KiCAD-MCP-Server.git
Set-Location .\KiCAD-MCP-Server
.\setup-windows.ps1 -ClientType manual
```

Le script installe les dépendances, compile le serveur et génère `windows-mcp-config.json`. Vérifier que le bilan indique que l'import de pcbnew, la compilation et la génération de la configuration ont réussi.

## 2. Configurer Codex

Depuis le dossier `KiCAD-MCP-Server`, reprendre les chemins Python détectés par le script.

```powershell
$settings = (Get-Content .\windows-mcp-config.json -Raw | ConvertFrom-Json).mcpServers.kicad
$entry = (Resolve-Path .\dist\index.js).Path
$nodeExe = (Get-Command node.exe).Source

codex mcp add kicad `
  --env "KICAD_PYTHON=$($settings.env.KICAD_PYTHON)" `
  --env "PYTHONPATH=$($settings.env.PYTHONPATH)" `
  --env "KICAD_AUTO_LAUNCH=false" `
  --env "KICAD_INTERACTIVE_SCHEMATIC=false" `
  -- $nodeExe $entry

codex mcp list
```

Vérifier que `kicad` apparaît dans la liste, puis redémarrer Codex Desktop.

Dans le projet local **Centrale meteo**, ouvrir **⋯ → Edit project** et sélectionner la racine du clone `weather_web_sensors` comme dossier principal. Cette racine contient le firmware et le dossier `hardware`. Démarrer un nouveau chat depuis ce projet pour utiliser ce dossier de travail.

## 3. Tester la lecture du schéma

Dans Codex, envoyer la demande suivante.

> Utilise le MCP kicad pour lister les composants de hardware/station-meteo-pico2.kicad_sch. Indique le nom de l'outil utilisé et le nombre de composants. Ne modifie aucun fichier.

Le test de la v0.9 a retourné **30 composants** avec `mcp__kicad__list_schematic_components`. La lecture utilise le fichier enregistré sur disque. Pour suivre le schéma visuellement, ouvrir `station-meteo-pico2.kicad_pro` dans KiCad.

Si le chemin relatif est introuvable, demander à Codex son dossier de travail courant. Un ancien chat peut encore utiliser le dossier OneDrive. Dans ce cas, utiliser un nouveau chat du projet local ou donner le chemin absolu du fichier dans le clone. Si l'outil expire malgré un chemin valide, consulter le dernier fichier `kicad_interface-*.log` sous `%USERPROFILE%\.kicad-mcp\logs`.

## Références

- [KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server)
- [Script Windows du serveur](https://github.com/mixelpixx/KiCAD-MCP-Server/blob/stable/setup-windows.ps1)
- [Configuration MCP dans Codex](https://developers.openai.com/codex/mcp)
- [Dossiers des projets locaux](https://learn.chatgpt.com/docs/projects#use-local-projects-for-folders-and-codebases)
