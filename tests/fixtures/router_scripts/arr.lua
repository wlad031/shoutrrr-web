local function compact(value)
  if value == nil then return nil end
  local text = tostring(value)
  text = string.gsub(text, "^%s+", "")
  text = string.gsub(text, "%s+$", "")
  if text == "" then return nil end
  return text
end

local function first_present(payload, paths)
  for _, path in ipairs(paths) do
    local cur = payload
    for part in string.gmatch(path, "[^.]+") do
      if type(cur) ~= "table" then cur = nil; break end
      cur = cur[part]
      if cur == nil then break end
    end
    local text = compact(cur)
    if text then return text end
  end
  return nil
end

local function item_title(payload)
  return first_present(payload, {
    "series.title", "movie.title", "artist.name", "author.name",
    "album.title", "book.title", "episode.title", "track.title",
  })
end

local function media_emoji(payload)
  if first_present(payload, {"series.title", "episode.title"}) then return "📺" end
  if first_present(payload, {"movie.title"}) then return "🎬" end
  if first_present(payload, {"artist.name", "album.title", "track.title"}) then return "🎵" end
  if first_present(payload, {"author.name", "book.title"}) then return "📚" end
  return "📌"
end

local function release_context(payload)
  local parts = {}
  local season = first_present(payload, {"episode.seasonNumber"})
  local episode = first_present(payload, {"episode.episodeNumber"})
  if season and episode then
    local sn = tonumber(season)
    local ep = tonumber(episode)
    if sn and ep then
      table.insert(parts, string.format("S%02dE%02d", sn, ep))
    else
      table.insert(parts, "S" .. season .. "E" .. episode)
    end
  elseif episode then
    table.insert(parts, "Episode " .. episode)
  end

  local quality = first_present(payload, {"episodeFile.quality", "movieFile.quality", "trackFile.quality", "bookFile.quality"})
  if quality then table.insert(parts, quality) end

  local release_title = first_present(payload, {"release.releaseTitle", "releaseTitle"})
  if release_title then table.insert(parts, release_title) end

  return parts
end

local function pretty_event_type(event_type)
  local replacements = {
    ApplicationUpdate = "Application Update",
    DownloadFailure = "Download Failure",
    HealthIssue = "Health Issue",
    HealthRestored = "Health Restored",
    ImportFailure = "Import Failure",
    ManualInteractionRequired = "Manual Interaction Required",
    MovieAdded = "Movie Added",
    SeriesAdd = "Series Added",
  }
  if replacements[event_type] then return replacements[event_type] end
  local s = string.gsub(event_type, "(%u)", " %1")
  s = string.gsub(s, "^%s+", "")
  return s
end

local function event_emoji(event_type, route)
  local key = string.lower(string.gsub(event_type or "", "%s+", ""))
  local emojis = {
    applicationupdate = "⬆️", authoradd = "📚", authordelete = "🗑️",
    bookdelete = "🗑️", download = "✅", downloadfailure = "🚨",
    grab = "🧲", healthissue = "🚨", healthrestored = "✅",
    importfailure = "🚨", manualinteractionrequired = "⚠️",
    movieadded = "🎬", moviedelete = "🗑️", seriesadd = "📺",
    seriesdelete = "🗑️", upgrade = "⬆️",
  }
  if emojis[key] then return emojis[key] end
  if route == "health" then return "🩺" end
  if route == "failure" then return "🚨" end
  if route == "import" then return "✅" end
  if route == "library" then return "📚" end
  if route == "application-update" then return "⬆️" end
  return "🔔"
end

local function url_encode(text)
  return string.gsub(text, "([^%w%-_%.~])", function(c)
    if c == " " then return "+" end
    return string.format("%%%02X", string.byte(c))
  end)
end

function transform(event, ctx)
  local route = tostring(ctx.route or "arr")
  route = string.gsub(route, "^arr/?", "")
  if route == "" then route = "arr" end

  local service = first_present(event, {"instanceName", "application", "source"}) or "Arr"
  local event_type = first_present(event, {"eventType"}) or route
  local title = item_title(event)

  local lines = { event_emoji(event_type, route) .. " " .. service .. " — " .. pretty_event_type(event_type) }
  if title then table.insert(lines, media_emoji(event) .. " " .. title) end

  local context = release_context(event)
  if #context > 0 then table.insert(lines, "📦 " .. table.concat(context, " • ")) end

  local message = first_present(event, {"message", "description", "healthIssue.message"})
  if message then table.insert(lines, "📝 " .. message) end

  if title then
    local year = first_present(event, {"series.year", "movie.year", "album.releaseDate", "book.releaseDate"})
    local query = title
    if year and string.match(year, "^%d%d%d%d") then query = title .. " " .. string.sub(year, 1, 4) end
    table.insert(lines, "🔗 Trakt: `https://app.trakt.tv/search?m=media&q=" .. url_encode(query) .. "`")
  end

  return {
    message = table.concat(lines, "\n"),
    tags = { "arr" },
  }
end
