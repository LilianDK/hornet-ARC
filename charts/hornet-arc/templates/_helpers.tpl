{{- define "hornet-arc.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "hornet-arc.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{- define "hornet-arc.selectorLabels" -}}
app.kubernetes.io/name: {{ include "hornet-arc.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/* Umgebungsvariablen: env, überschrieben durch die Kurzform llm.* */}}
{{- define "hornet-arc.env" -}}
{{- $env := deepCopy (.Values.env | default dict) }}
{{- with .Values.llm }}
{{- with .baseUrl }}{{ $_ := set $env "HORNET_LLM_URL" . }}{{ end }}
{{- with .model }}{{ $_ := set $env "HORNET_LLM_MODEL" . }}{{ end }}
{{- if eq (toString .verifyTls) "false" }}{{ $_ := set $env "HORNET_LLM_VERIFY_TLS" "0" }}{{ end }}
{{- end }}
{{- range $k, $v := $env }}
- name: {{ $k }}
  value: {{ $v | quote }}
{{- end }}
{{- end }}

{{- define "hornet-arc.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{ include "hornet-arc.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}
