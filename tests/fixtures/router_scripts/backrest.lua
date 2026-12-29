local labels = {
  [0] = "ℹ️ Info",
  [1] = "❌ Failure",
  [2] = "✅ Success",
  [3] = "⚠️ Warning",
  [4] = "🔄 Starting",
}

function transform(event, ctx)
  local repo = event.Repo or {}
  local duration = "N/A"
  if event.Duration ~= nil then
    duration = string.format("%.2f", tonumber(event.Duration) / 1000000000)
  end
  local message = string.format(
    "%s: %s (%s)\nEvent: %s\nStatus: %s\nTime: %s\nDuration: %s seconds\nError: %s",
    tostring(event.Task or "Backrest"),
    tostring(repo.id or repo.Id or "Unknown Repo"),
    tostring(repo.uri or repo.Uri or "Unknown URI"),
    tostring(event.Event or "Unknown Event"),
    labels[tonumber(event.Event)] or "ℹ️ Info",
    tostring(event.CurTime or "N/A"),
    duration,
    tostring(event.Error or "N/A")
  )
  local tags = { "alerts" }
  if tonumber(event.Event) == 1 or tonumber(event.Event) == 3 then
    tags = { "alerts", "important_push" }
  end
  return { message = message, tags = tags }
end
