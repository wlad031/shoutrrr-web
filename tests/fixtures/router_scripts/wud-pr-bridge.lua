function transform(event, ctx)
  local status = tostring(event.status or "unknown")
  local message = "WUD PR bridge: " .. tostring(event.step or "unknown") .. " (" .. status .. ")"
  if event.image then
    message = message .. "\nImage: " .. tostring(event.image)
  end
  if event.tag then
    message = message .. ":" .. tostring(event.tag)
  end
  if event.detail then
    message = message .. "\n" .. tostring(event.detail)
  end
  local tags = { "alerts" }
  if status == "failure" then
    tags = { "alerts", "important_push" }
  end
  return { message = message, tags = tags }
end
