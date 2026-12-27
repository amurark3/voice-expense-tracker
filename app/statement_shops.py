"""Shops and services that millions pay, so that their names and categories need no model."""

# Paid online: a city or "Limited" after the name says nothing.
ONLINE = frozenset(
    "swiggy zomato blinkit zepto bigbasket instamart jiomart dominos ola uber rapido irctc makemytrip redbus pharmeasy "
    "airtel jio myntra ajio flipkart amazon meesho netflix spotify bookmyshow hotstar goibibo ixigo cleartrip nykaa "
    "licious eatsure faasos dunzo netmeds practo groww zerodha upstox unacademy vedantu byjus youtube cultfit "
    "nobroker mygate".split())
SHOPS = ONLINE | {"dmart", "apollo", "starbucks", "croma", "decathlon", "bescom", "chaayos"}
# The companies behind the shops, as card machines and mandates print them.
COMPANIES = {
    "bundl technologies": "Swiggy", "eternal limited": "Zomato", "eternal ltd": "Zomato", "blink commerce": "Blinkit",
    "kiranakart technologies": "Zepto", "zepto marketplace": "Zepto", "innovative retail concepts": "Bigbasket",
    "supermarket grocery supplies": "Bigbasket", "avenue supermarts": "Dmart", "avenue e commerce": "Dmart",
    "ani technologies": "Ola", "roppen transportation": "Rapido", "fashnear technologies": "Meesho",
    "indian railway catering": "IRCTC", "bharti airtel": "Airtel", "reliance jio": "Jio",
    "big tree entertainment": "Bookmyshow", "jubilant foodworks": "Dominos", "tata starbucks": "Starbucks",
    "sunshine teahouse": "Chaayos",
}
NOISE = frozenset(
    "ltd limited pvt private india in internet online com www order orders technologies technology services systems system syst new "
    "mumbai delhi bangalore bengaluru hyderabad chennai kolkata pune gurgaon gurugram noida ahmedabad jaipur kochi lucknow "
    "l li lim limi limit p pv priv ind".split())
# What a shop adds to its name in a payment address.
BUSINESS = frozenset(
    "pay payu paytm upi store stores order orders online rzp razorpay payment payments india food foods mart money cabs rides trip "
    "bill bills billdesk recharge prepaid postpaid fiber dth merchant collect cashfree instamart autopay mandate bd rapid".split())
# The first that fits counts, so the narrower names come first.
RULES = {
    "milk_dairy": "country delight|milkbasket|mother dairy|nandini milk|aavin",
    "groceries": "blinkit|zepto|bigbasket|big basket|dmart|d mart|instamart|jiomart|kirana|licious|reliance fresh|"
                 "reliance smart|more supermarket|more retail|ratnadeep|spencers|natures basket|star bazaar|super ?market|"
                 "provision stores?|metro cash",
    "eating_out": "swiggy|zomato|dominos|mcdonalds|kfc|restaurant|dhaba|burger king|pizza hut|subway|haldirams?|"
                  "barbeque nation|eatsure|faasos|behrouz|biryani|bhojanalaya",
    "fuel": "indian oil|indianoil|iocl|hpcl|bpcl|bharat petroleum|hindustan petroleum|petrol|petroleum|nayara|filling station|"
            "fuels?|hp petrol|jio bp|cng",
    "entertainment": "netflix|spotify|bookmyshow|hotstar|jiohotstar|prime video|amazon prime|sonyliv|zee(?=$| tv| ent| music)|pvr|inox|youtube|"
                     "google play|apple services",
    "home_items": "croma|reliance digital|vijay sales|ikea|pepperfry",
    "clothes_shopping": "myntra|ajio|flipkart|amazon|meesho|snapdeal|tata cliq|westside|zudio|pantaloons|max fashion|"
                        "metro shoes|bata|decathlon",
    "local_travel": "ola(?=$| cabs?| auto| electric| money)|uber|rapido|metro|fastag|namma yatri|dmrc|bmtc|blusmart",
    "trips": "irctc|makemytrip|indigo|redbus|goibibo|cleartrip|ixigo|air india|akasa air|spicejet|oyo|airbnb|abhibus",
    "health": "apollo|pharmeasy|medplus|pharmacy|hospital|netmeds|practo|chemists?|medicals?|clinic|diagnostics?|thyrocare|"
              "lal path ?labs|cult ?fit|star health",
    "bijli_gas_water": "bescom|tata power|adani electricity|msedcl|mahadiscom|tangedco|tneb|bses|torrent power|electricity|"
                       "indane|bharat gas|hp gas|mahanagar gas|indraprastha gas",
    "recharge_internet": "airtel|jio(?=$| fib| recharge| pre| post| mobile| platforms| infocomm)|bsnl|recharge|vodafone|vi(?=$| pre| post| recharge| mobile)|act fibernet|hathway|tata play|dish tv|excitel",
    "emi_loans": "emi|bajaj finance|bajaj finserv|bajajfin|home credit|loan",
    "savings_gold": "groww|zerodha|upstox|lic|sip|mutual fund|indian clearing corp(?:oration)?|kuvera|angel one|ppf",
    "school_tuition": "byjus|unacademy|vedantu|physicswallah",
    "personal_care": "nykaa|lakme|salon|parlour",
    "rent_society": "rent|nobroker|mygate",
    "chai_snacks": "chaayos|chai|tea|coffee|starbucks|chai point|blue tokai",
}
