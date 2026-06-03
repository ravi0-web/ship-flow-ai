$content = Get-Content 'C:\Users\Rohan\.gemini\antigravity\brain\7edfaa38-4c10-4f0d-824c-7c574fcc1596\.system_generated\steps\3\content.md' -Raw

# Get more conversation chunks to understand the full requirements
Write-Host "=== CHUNK 4 (450k-455k) ==="
$chunk4 = $content.Substring(450000, 5000)
Write-Host $chunk4

Write-Host "`n=== CHUNK 5 (455k-460k) ==="
$chunk5 = $content.Substring(455000, 5000)
Write-Host $chunk5

Write-Host "`n=== CHUNK 6 (460k-465k) ==="
$chunk6 = $content.Substring(460000, 5000)
Write-Host $chunk6
