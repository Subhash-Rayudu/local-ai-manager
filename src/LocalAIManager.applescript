property runnerRelativePath : "Library/Application Support/LocalAI/bin/local-ai"

on run
	set runnerPath to POSIX path of (path to home folder) & runnerRelativePath
	repeat
		set selectedAction to choose from list {"Status and models", "Start service", "Stop service", "Restart service", "Switch model profile", "Open local chat", "Run quick test", "View service logs", "Edit configuration", "Apply configuration and restart"} with title "Local AI Manager" with prompt "Private local inference controls" OK button name "Run" cancel button name "Quit"
		if selectedAction is false then return
		set actionName to item 1 of selectedAction
		try
			if actionName is "Status and models" then
				set resultText to do shell script quoted form of runnerPath & " status"
			else if actionName is "Start service" then
				set resultText to do shell script quoted form of runnerPath & " start"
			else if actionName is "Stop service" then
				set resultText to do shell script quoted form of runnerPath & " stop"
			else if actionName is "Restart service" then
				set resultText to do shell script quoted form of runnerPath & " restart"
			else if actionName is "Switch model profile" then
				set profileOutput to do shell script quoted form of runnerPath & " profiles"
				set profileOptions to paragraphs of profileOutput
				set selectedProfile to choose from list profileOptions with title "Select local model" with prompt "Only one model is kept loaded at a time." OK button name "Load" cancel button name "Cancel"
				if selectedProfile is false then
					set resultText to "Profile switch cancelled."
				else
					set resultText to do shell script quoted form of runnerPath & " use " & quoted form of item 1 of selectedProfile
				end if
			else if actionName is "Open local chat" then
				do shell script quoted form of runnerPath & " open"
				set resultText to "Opened the local chat UI in your browser."
			else if actionName is "Run quick test" then
				set profileOutput to do shell script quoted form of runnerPath & " profiles"
				set profileOptions to paragraphs of profileOutput
				set selectedProfile to choose from list profileOptions with title "Select profile to test" with prompt "Run a short local-only inference check." OK button name "Test" cancel button name "Cancel"
				if selectedProfile is false then
					set resultText to "Quick test cancelled."
				else
					set resultText to do shell script quoted form of runnerPath & " test " & quoted form of item 1 of selectedProfile
				end if
			else if actionName is "View service logs" then
				set resultText to do shell script quoted form of runnerPath & " logs"
			else if actionName is "Edit configuration" then
				do shell script quoted form of runnerPath & " config"
				set resultText to "Opened config.json in TextEdit. Choose “Apply configuration and restart” after saving."
			else if actionName is "Apply configuration and restart" then
				set resultText to do shell script quoted form of runnerPath & " apply"
			end if
			display dialog resultText with title "Local AI Manager" buttons {"Back"} default button "Back"
		on error errorMessage number errorNumber
			display dialog errorMessage with title "Local AI Manager — error " & errorNumber buttons {"Back"} default button "Back" with icon stop
		end try
	end repeat
end run
