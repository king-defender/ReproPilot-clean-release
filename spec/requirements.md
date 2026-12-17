# Account
Page: account.html
Widths: 320, 375, 768, 1280
Functional: Fill Email with qa@example.test > Click Continue => Show Welcome
Negative: Click Continue => Show Email required
Negative: Fill Email with invalid > Click Continue => Show Invalid email
Conditional: Click Business > Click Continue => Show Company required
Boundary: Fill Company with AB > Click Business > Click Continue => Show Company too short
# Reading shelf
Page: tabs.html
Widths: 320, 375, 1280
Functional: Click Saved => Selected Saved
Functional: Click Saved > Click Recent => Selected Recent
