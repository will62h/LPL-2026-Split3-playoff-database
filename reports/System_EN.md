# Data engineering and analytical system architecture

**Research digest · from a course schema to reproducible research**

Five original tables model teams, players, series, games and appearances. Extensions store source identifiers, draft actions, role assignments and two evidence tables. Four migrations yield twelve tables and twelve views.

An offline replay checks an input manifest, prepares normalized tables and reconciles picked champions with final appearances. SQL views enumerate eligible champions at each mid selection. A Python replay compares seven result sets, including 6,269 eligible decision-champion pairs.

Evidence handling separates rounded strings, integer readings, conflicts, camera cuts and ineligible time points. The optional dashboard reader compares SQL rows with local observations. The public build uses research summaries when the inputs are absent. No hosted database is required.
