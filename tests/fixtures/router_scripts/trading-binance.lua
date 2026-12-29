local function get(tbl, path, default)
  local cur = tbl
  for part in string.gmatch(path, "[^.]+") do
    if type(cur) ~= "table" then return default end
    cur = cur[part]
    if cur == nil then return default end
  end
  return cur
end

local function clean(text)
  -- shoutrrr-web uses Telegram MarkdownV2 for this target. Avoid the raw blockquote
  -- marker that Telegram rejects in unescaped text; keep the message otherwise plain.
  return string.gsub(tostring(text or ""), ">", "›")
end

local function non_empty_table(tbl)
  return type(tbl) == "table" and next(tbl) ~= nil
end

function transform(event, ctx)
  local request = event.request or {}
  local order_request = event.order_request or {}
  local success = event.order_success_response or {}
  local order_error = event.order_error_response
  local validation_error = event.validation_error or {}

  local symbol = get(request, "ticker", order_request.symbol or "unknown")
  local action = string.upper(tostring(get(request, "strategy.order.action", order_request.side or "unknown")))
  local price = tostring(get(request, "strategy.order.price", get(request, "price.close", "unknown")))
  local quantity = tostring(get(request, "strategy.order.contracts", order_request.quantity or order_request.quoteOrderQty or "unknown"))

  local icon = "ℹ️"
  local status = "processed"
  if non_empty_table(success) then
    icon = "✅"
    status = "order placed"
  elseif non_empty_table(validation_error) then
    icon = "⚠️"
    status = "validation blocked"
  elseif type(order_error) == "string" and order_error ~= "" then
    icon = "🚨"
    status = "order failed"
  end

  local lines = {
    icon .. " TradingView → Binance " .. status,
    "Symbol: " .. tostring(symbol),
    "Action: " .. tostring(action),
    "Price: " .. price,
    "Quantity: " .. quantity,
  }

  if non_empty_table(order_request) then
    table.insert(lines, "Order: " .. tostring(order_request.side or "?") .. " " .. tostring(order_request.type or "?") .. " " .. tostring(order_request.quantity or order_request.quoteOrderQty or "?"))
  end
  if non_empty_table(validation_error) then
    table.insert(lines, "Validation: " .. tostring(validation_error.error or "blocked"))
  end
  if type(order_error) == "string" and order_error ~= "" then
    table.insert(lines, "Error: " .. order_error)
  end
  local order_id = success.orderId or success.clientOrderId
  if order_id ~= nil then
    table.insert(lines, "Order id: " .. tostring(order_id))
  end

  return {
    message = clean(table.concat(lines, "\n")),
    tags = { "trading" },
  }
end
