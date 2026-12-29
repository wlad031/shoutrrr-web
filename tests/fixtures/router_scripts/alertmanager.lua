local function sanitize_message(text)
  -- shoutrrr-web sends alerts to Telegram with MarkdownV2. A raw '>' can make
  -- Telegram reject the message; keep formatting plain and avoid backslash
  -- escaping here because the current shoutrrr-web path forwards it poorly.
  return string.gsub(tostring(text or ""), ">", "›")
end

local function country_flag(country)
  local code = string.upper(tostring(country or ""))
  if #code ~= 2 or not string.match(code, "^%a%a$") then return "🌍" end
  local a = 0x1F1E6
  local b1 = string.byte(code, 1) - string.byte("A")
  local b2 = string.byte(code, 2) - string.byte("A")
  -- Lua's utf8.char is exposed by the router sandbox.
  return utf8.char(a + b1) .. utf8.char(a + b2)
end

local function vpn_change_message(alert, status)
  local labels = alert.labels or {}
  local flag = country_flag(labels.country)
  local previous_flag = country_flag(labels.previous_country)
  local previous_country = labels.previous_country or "unknown"
  local country = labels.country or "unknown"
  local city = labels.city or "unknown"
  local region = labels.region or "unknown"
  local ip = labels.ip or "unknown"
  local previous_ip = labels.previous_ip or "unknown"
  local org = labels.org or "unknown"
  if status == "resolved" then
    return "✅ VPN location alert resolved " .. flag .. " " .. country .. " " .. city
  end
  return table.concat({
    "🚨 VPN changed " .. previous_flag .. " " .. previous_country .. " to " .. flag .. " " .. country,
    "📍 " .. city .. " " .. region,
    "🌐 IP " .. previous_ip .. " to " .. ip,
    "🏢 " .. org,
    "🧲 qBittorrent via Gluetun",
  }, "\n")
end

local function download_client_message(alert, status)
  local labels = alert.labels or {}
  local annotations = alert.annotations or {}
  local client = labels.client or labels.app or labels.job or "download client"
  local event = labels.event or "event"
  local item = labels.name or labels.alias or labels.instance or "unknown"
  local summary = annotations.summary or annotations.description or ""
  local value = annotations.value or ""
  local icon = "📥"
  if client == "qbittorrent" then icon = "🧲" end
  if status == "resolved" then
    return "✅ " .. client .. " " .. event .. " alert resolved: " .. item
  end
  local lines = { icon .. " " .. client .. " " .. event .. ": " .. item }
  if summary ~= "" then table.insert(lines, summary) end
  if value ~= "" then table.insert(lines, value) end
  return table.concat(lines, "\n")
end

local function alert_message(payload)
  local alerts = payload.alerts or {}
  local status = payload.status or "firing"
  local lines = { "Alertmanager " .. status .. ": " .. tostring(#alerts) .. " alert(s)" }

  local limit = #alerts
  if limit > 10 then limit = 10 end
  for i = 1, limit do
    local alert = alerts[i]
    local labels = alert.labels or {}
    local annotations = alert.annotations or {}
    local name = labels.alertname or "unknown"
    if name == "VpnEgressLocationChanged" then
      table.insert(lines, vpn_change_message(alert, status))
    elseif labels.notification_tag == "arr" or string.match(name, "^DownloadClient") then
      table.insert(lines, download_client_message(alert, status))
    else
      local severity = labels.severity or "unknown"
      local instance = labels.instance or ""
      local summary = annotations.summary or annotations.description or ""
      local prefix = "- [" .. severity .. "] " .. name
      if instance ~= "" then prefix = prefix .. " (" .. instance .. ")" end
      if summary ~= "" then
        table.insert(lines, prefix .. ": " .. summary)
      else
        table.insert(lines, prefix)
      end
    end
  end

  return table.concat(lines, "\n")
end

local function alert_tags(payload)
  local alerts = payload.alerts or {}
  for _, alert in ipairs(alerts) do
    local labels = alert.labels or {}
    if labels.notification_tag == "arr" then
      return { "arr" }
    end
  end

  for _, alert in ipairs(alerts) do
    local labels = alert.labels or {}
    if labels.severity == "critical" then
      return { "alerts", "important_push" }
    end
  end
  return { "alerts" }
end

function transform(event, ctx)
  local alerts = event.alerts or {}
  if event.status == "resolved" then
    for _, alert in ipairs(alerts) do
      local labels = alert.labels or {}
      if labels.notification_tag == "arr" then
        return { message = sanitize_message("ignored resolved arr alert"), tags = { "arr" }, send = false }
      end
    end
  end

  return {
    message = sanitize_message(alert_message(event)),
    tags = alert_tags(event),
  }
end
