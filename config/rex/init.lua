-- Rex config, migrated from tmux (~/.tmux.conf) and Ghostty.

-- tmux: prefix ctrl+a
rex.bind("ctrl+a>ctrl+a", "pane.send_key", { key = "ctrl+a" })      -- ~/.tmux.conf:3
rex.bind("ctrl+a>r", "client.config.reload")                         -- ~/.tmux.conf:9
rex.bind("ctrl+a>shift+\\", "pane.split", { direction = "right" })   -- ~/.tmux.conf:14
rex.bind("ctrl+a>shift+-", "pane.split", { direction = "down" })     -- ~/.tmux.conf:15
rex.bind("ctrl+j", "pane.resize", { direction = "down" })            -- ~/.tmux.conf:17
rex.bind("ctrl+k", "pane.resize", { direction = "up" })              -- ~/.tmux.conf:18
rex.bind("ctrl+h", "pane.resize", { direction = "left" })            -- ~/.tmux.conf:19
rex.bind("ctrl+l", "pane.resize", { direction = "right" })           -- ~/.tmux.conf:20
rex.bind("ctrl+a>h", "pane.focus", { direction = "left" })           -- ~/.tmux.conf:23
rex.bind("ctrl+a>j", "pane.focus", { direction = "down" })           -- ~/.tmux.conf:24
rex.bind("ctrl+a>k", "pane.focus", { direction = "up" })             -- ~/.tmux.conf:25
rex.bind("ctrl+a>l", "pane.focus", { direction = "right" })          -- ~/.tmux.conf:26

-- tmux's built-in window and pane navigation (not in .tmux.conf, so tmux defaults).
rex.bind("ctrl+a>c", "client.tab.new")                               -- new-window
rex.bind("ctrl+a>n", "client.tab.next")                              -- next-window
rex.bind("ctrl+a>p", "client.tab.previous")                          -- previous-window
for i = 0, 9 do                                                      -- select-window -t :N (tmux counts from 0, Rex from 1)
  rex.bind("ctrl+a>" .. i, "client.tab.goto", { index = i + 1 })
end
rex.bind("ctrl+a>w", "pane.go_to")                                   -- choose-tree
rex.bind("ctrl+a>o", "pane.focus_next")                              -- select-pane -t :.+
rex.bind("ctrl+a>z", "pane.zoom")                                    -- resize-pane -Z (toggle zoom)
rex.bind("ctrl+a>[", "pane.copy_mode.enter")                         -- copy-mode
rex.bind("ctrl+a>up", "pane.focus", { direction = "up" })            -- select-pane -U (bind -r)
rex.bind("ctrl+a>down", "pane.focus", { direction = "down" })        -- select-pane -D (bind -r)
rex.bind("ctrl+a>left", "pane.focus", { direction = "left" })        -- select-pane -L (bind -r)
rex.bind("ctrl+a>right", "pane.focus", { direction = "right" })      -- select-pane -R (bind -r)

-- Repeat mode stands in for tmux's bind -r: ctrl+a ctrl+r enters, enter or escape leaves.
rex.mode("repeat", { exclusive = true })
rex.bind("ctrl+a>ctrl+r", "client.mode.enter", { name = "repeat" })
rex.bind("repeat/enter", "client.mode.exit")
rex.bind("repeat/escape", "client.mode.exit")

rex.bind("ctrl+a>ctrl+tab", "client.tab.next")                       -- ~/.tmux.conf:28
rex.bind("repeat/ctrl+tab", "client.tab.next")                       -- ~/.tmux.conf:28
rex.bind("repeat/up", "pane.focus", { direction = "up" })            -- tmux default, bind -r
rex.bind("repeat/down", "pane.focus", { direction = "down" })        -- tmux default, bind -r
rex.bind("repeat/left", "pane.focus", { direction = "left" })        -- tmux default, bind -r
rex.bind("repeat/right", "pane.focus", { direction = "right" })      -- tmux default, bind -r
