# Chuẩn bị môi trường Spark cục bộ trên Windows (không cần winutils.exe).
# Tải thư viện filesystem GlobalMentor từ Maven Central và kiểm tra SHA-256 trước khi dùng.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$jar = Join-Path $root 'tools\hadoop-bare-naked-local-fs-0.1.0.jar'
$expected = 'E0CC30FB0531EB0B59468DC0ABF5B257533D2365B5E9F45E795EDD707AA78C62'
$url = 'https://repo.maven.apache.org/maven2/com/globalmentor/hadoop-bare-naked-local-fs/0.1.0/hadoop-bare-naked-local-fs-0.1.0.jar'

New-Item -ItemType Directory -Force (Split-Path $jar) | Out-Null
if (-not (Test-Path $jar)) {
    Invoke-WebRequest $url -OutFile $jar
}
if ((Get-FileHash $jar -Algorithm SHA256).Hash -ne $expected) {
    Remove-Item $jar
    throw 'Checksum không khớp, đã xóa tệp tải về.'
}
Write-Output "Đã sẵn sàng: $jar"
Write-Output 'Kiểm tra Java 17+ bằng: java -version'
