local function get(tbl, path, default)
  local cur = tbl
  for part in string.gmatch(path, "[^.]+") do
    if type(cur) ~= "table" then return default end
    cur = cur[part]
    if cur == nil then return default end
  end
  return cur
end

function transform(event, ctx)
  local event_type = event.event or event.status or "unknown"
  local container = event.container or {}
  local name = get(container, "Name", "")
  name = string.gsub(name, "^/", "")
  local image = get(container, "Config.Image", "unknown image")
  local emoji = ({ start = "🟢", stop = "⛔", restart = "🔄" })[event_type] or "⁉️"
  return {
    message = string.format("🐳 Docker event!\n%s\n%s %s: %s", image, emoji, name, event_type),
    tags = { "alerts" },
  }
end
