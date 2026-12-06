-- Blank sheets of paper: any scroll whose text has no words or images once HTML tags and
-- whitespace are removed. The skip-to-inventory take and the Book Worm "(Read)" exception
-- both use this test, so every form of plain paper is decided the same way.
local this = {}

function this.isBlankSheet(book)
    if not book or book.type ~= tes3.bookType.scroll then return false end
    local raw = book.text or ""
    return #raw:gsub("<[^>]*>", ""):gsub("%s+", "") == 0 and not raw:lower():find("<img", 1, true)
end

return this
