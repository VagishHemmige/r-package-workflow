# Tests that need real data or live services run only when
# {{PKG}}_LIVE_TESTS is "true". Routine tests and CI stay offline.
# If live tests also need a data location, add its variable to the condition
# and to the message, as usRds does with USRDS_WD.
skip_if_not_live <- function() {
  testthat::skip_if_not(
    identical(Sys.getenv("{{PKG}}_LIVE_TESTS"), "true"),
    "Needs real data or live services: set {{PKG}}_LIVE_TESTS=true."
  )
}
