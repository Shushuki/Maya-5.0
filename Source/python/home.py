"""Words that would tell viewers where the user lives. Only stage.py reads them, and nothing here is ever shown or said.
A town from CITY in .env and the words of MAYA_PRIVATE_WORDS come on top."""
TOWN = 'Brumunddal'              # what the weather uses when CITY is empty
# The country and what belongs to it. A viewer may write these, she never does while viewers can hear her
HINTS = (r"norw(?:ay|egians?)|norge|norsk\w*|nordmenn|nordmann|nynorsk|bokm[aå]l|scandinavi\w*|nordic\w*|oslo|bergen|trondheim|stavanger|troms[oø]|kristiansand|lillehammer|hamar|gj[oø]vik|innlandet|hedmark|oppland|mj[oø]sa|ringsaker|moelv|"
    r"brunost|brown cheese|geitost|gudbrandsdal\w*|lefse|lutefisk|rakfisk|fårik[aå]l|kvikk lunsj|fjords?|kroners?|kr\b|syttende mai|17(?:th)? (?:of )?may|vipps|nrk|komplett|finn\.no|yr\.no|bunad\w*|hytte\w*")
