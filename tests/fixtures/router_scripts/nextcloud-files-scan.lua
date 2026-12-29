function transform(event, ctx)
  local user = tostring(event.user or "unknown")
  if event.status == "success" then
    return {
      message = "✅ Nextcloud files scan (" .. user .. ") completed successfully!",
      tags = { "alerts" },
    }
  end
  local output = tostring(event.output or "")
  return {
    message = "🚨 Nextcloud files scan (" .. user .. ") failed!\nExit code: " .. tostring(event.exitCode or "unknown") .. "\n" .. output,
    tags = { "alerts", "important_push" },
  }
end
