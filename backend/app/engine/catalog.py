"""Domain knowledge used by the deterministic engines.

A *capability* is a thing a project can contain ("Checkout", "Refunds"). The catalog says how to
recognise one in text, what it depends on, what it can replace and what to ask about it.
Nothing in here decides what a client wants: it only structures and questions what they said.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RiskTemplate:
    title: str
    severity: str
    why: str
    consequence: str
    question: str


@dataclass(frozen=True)
class Capability:
    key: str
    label: str
    group: str
    description: str
    pattern: str
    question: str
    replaces: tuple[str, ...] = ()
    introduces: tuple[str, ...] = ()
    risks: tuple[RiskTemplate, ...] = ()


@dataclass(frozen=True)
class Topic:
    """Something a project of a given type normally needs decided."""

    title: str
    capability: str
    covered_by: tuple[str, ...]
    description: str
    risk: str
    question: str
    severity: str = "medium"


@dataclass(frozen=True)
class Edge:
    """source depends on target. 'requires' = cannot exist without it; 'uses' = needs rework."""

    source: str
    target: str
    kind: str
    why: str


GROUPS = [
    "Project", "Customers", "Content", "Products", "Bookings", "Workspace", "Orders", "Payments",
    "Delivery", "Communication", "Other",
]

_CAPS = [
    # --- Project -----------------------------------------------------------------------------
    Capability("ecommerce_site", "E-commerce website", "Project", "The online shop itself.",
        r"\be-?commerce\b|\bonline (?:store|shop|boutique)\b|\bweb ?(?:store|shop)\b|\bsell (?:\w+ ){0,4}online\b",
        "Which products will you sell first, and who buys them?"),
    Capability("booking_site", "Booking platform", "Project", "Where visitors reserve time slots.",
        r"\b(?:booking|appointment|reservation|scheduling) (?:\w+ )?(?:site|website|app|platform|system)\b",
        "What exactly do people book, and for how long?"),
    Capability("saas_app", "Web application", "Project", "A signed-in web product.",
        r"\bsaas\b|\bweb ?app(?:lication)?\b|\b(?:management|crm|erp|inventory|tracking) (?:system|software|platform|tool)\b|\bportal\b",
        "Who are the different kinds of user, and what does each one do first?"),
    Capability("mobile_app", "Mobile app", "Project", "An app for phones.",
        r"\b(?:mobile|android|ios|iphone|phone) app(?:lication)?s?\b|\ban app\b",
        "Is it for Android, iPhone or both at launch?"),
    Capability("marketing_site", "Website", "Project", "A public website.",
        r"\b(?:portfolio|landing page|company website|business website|web ?site|website)\b",
        "What should a visitor do before leaving the site?"),
    Capability("visual_style", "Visual design", "Project", "Look, feel and brand quality.",
        r"\b(?:brand(?:ing)? guidelines?|logo|colou?r palette|figma|design system)\b",
        "Can you share three websites whose design you like, and what you like about each?"),
    Capability("ui_style", "Interface style", "Project", "The visual direction of the interface.",
        r"(?!x)x", "Which current websites feel right to you, and why?"),
    Capability("timeline", "Launch timeline", "Project", "When the product goes live.",
        r"(?!x)x", "What is driving the launch date?"),
    Capability("deadline", "Exact deadline", "Project", "The agreed delivery date.",
        r"(?!x)x", "What exact date must this be live, and what happens if it slips?"),
    Capability("budget", "Budget", "Project", "The money available for the work.",
        r"\bbudget\b", "What budget range have you set aside for this project?"),
    # --- Customers ---------------------------------------------------------------------------
    Capability("registration", "Registration", "Customers", "Customers create an account.",
        r"\bregist(?:er|ers|ration)\b|\bsign[- ]?ups?\b|\bcreate (?:an |their )?accounts?\b|\b(?:user|customer|member) accounts?\b|\bmembership\b|\baccounts?\b",
        "Should customers create an account, or can they use the site as guests?"),
    Capability("login", "Login", "Customers", "Returning customers sign in.",
        r"\blog[- ]?in\b|\bsign[- ]?in\b|\bauthenticat\w+\b", "How should people sign in?"),
    Capability("password_recovery", "Password Recovery", "Customers", "Customers regain access to an account.",
        r"\bpassword (?:recovery|reset)\b|\b(?:reset|forgot(?:ten)?) (?:\w+ )?password\b",
        "How should someone who forgets their password get back in?"),
    Capability("customer_profiles", "Customer Profiles", "Customers", "Saved details and history.",
        r"\bprofiles?\b|\border history\b|\bsaved address(?:es)?\b", "What should a customer see in their profile?"),
    # --- Products ----------------------------------------------------------------------------
    Capability("categories", "Categories", "Products", "How the product catalogue is organised.",
        r"\bcategor(?:y|ies)\b|\bcatalog(?:ue)?s?\b|\bcollections?\b|\bproduct (?:list|listing|page)s?\b|\b\d+ (?:products|items|skus|designs)\b",
        "How many products will you launch with, and how are they grouped?"),
    Capability("inventory", "Inventory", "Products", "Stock levels for each product.",
        r"\binventory\b|\bstock\b", "Who updates stock, and what happens when an item sells out?"),
    Capability("product_images", "Product Images", "Products", "Photography for each product.",
        r"\b(?:product )?(?:images|photos|photography|pictures)\b", "Do you already have product photos, or do they need to be made?"),
    Capability("search", "Search & Filters", "Products", "Finding things quickly.",
        r"\bsearch(?:able|ing)?\b|\bfilters?\b", "What do customers most often search or filter by?"),
    Capability("reviews", "Reviews", "Products", "Ratings and customer reviews.",
        r"\breviews?\b|\bratings?\b", "Who approves reviews before they appear?"),
    # --- Orders ------------------------------------------------------------------------------
    Capability("cart", "Shopping Cart", "Orders", "Items a customer intends to buy.",
        r"\b(?:shopping )?(?:cart|basket)\b", "Should the cart be remembered between visits?"),
    Capability("checkout", "Checkout", "Orders", "The steps that turn a cart into an order.",
        r"\bcheck ?out\b", "What information must you collect before an order is placed?"),
    Capability("order_tracking", "Order Tracking", "Orders", "Customers follow an order's progress.",
        r"\border (?:tracking|status)\b|\btrack(?:ing)? (?:\w+ ){0,2}(?:orders?|parcels?|shipments?|deliver(?:y|ies))\b",
        "Which order stages should a customer be able to see?"),
    Capability("whatsapp_ordering", "WhatsApp Ordering", "Orders", "Customers place orders in a WhatsApp chat.",
        r"\b(?:order|buy|purchas|check ?out)\w*\b[^.!?\n]{0,60}\bwhats ?app\b|\bwhats ?app\b[^.!?\n]{0,60}\b(?:order|buy|purchas|check ?out)\w*",
        "Who replies to WhatsApp orders, and during which hours?",
        replaces=("payment_gateway",), introduces=("order_message", "manual_order_confirmation", "manual_payment"),
        risks=(
            RiskTemplate("WhatsApp orders depend on a person replying", "high",
                "Orders arrive as chat messages, so nothing is confirmed until someone answers.",
                "Orders can be missed, duplicated or delayed at busy times.",
                "Who replies to WhatsApp orders, during which hours, and who covers when they are away?"),
            RiskTemplate("No automatic proof of payment", "high",
                "Without a payment gateway, the system cannot verify that money arrived.",
                "Goods may ship before payment, and accounts must be reconciled by hand.",
                "How will customers pay for a WhatsApp order, and who checks the payment before dispatch?"),
        )),
    Capability("order_message", "Order Message", "Orders", "Turns the cart into a pre-filled WhatsApp message.",
        r"(?!x)x", "Which details must a WhatsApp order message contain?"),
    Capability("manual_order_confirmation", "Manual Order Confirmation", "Orders", "A person accepts each order.",
        r"\b(?:manual(?:ly)?|phone|call) (?:order )?confirm\w*\b", "Who confirms an order, and how quickly?"),
    # --- Payments ----------------------------------------------------------------------------
    Capability("payment_gateway", "Payment Gateway", "Payments", "Takes online payments.",
        r"\bpayment gateway\b|\bonline payments?\b|\bpay(?:s|ing|ments?)?\b(?: \w+){0,3} online\b|\brazorpay\b|\bstripe\b|\bpaypal\b|\b(?:credit|debit) cards?\b|\bcard payments?\b|\bpay(?:s|ing)? (?:by|with) card\b|\bupi\b|\bnet ?banking\b",
        "Which payment methods must work on day one, and do you already have a merchant account?",
        replaces=("cash_on_delivery", "manual_payment", "whatsapp_ordering"),
        introduces=("payment_confirmation", "refunds"),
        risks=(RiskTemplate("Payment provider approval takes time", "medium",
            "Gateways verify the business before live payments are enabled.",
            "Launch can be blocked even when the site is finished.",
            "Do you already have an approved merchant account?"),)),
    Capability("payment_confirmation", "Payment Confirmation", "Payments", "Confirms that money was received.",
        r"\bpayment confirm\w*\b|\b(?:payment )?receipts?\b|\binvoices?\b", "What should a customer receive after paying?"),
    Capability("refunds", "Refunds", "Payments", "Returning money to customers.",
        r"\brefunds?\b|\breturns?(?: policy)?\b|\bexchanges?\b", "What is your refund and return policy?"),
    Capability("cash_on_delivery", "Cash on Delivery", "Payments", "Customers pay the courier.",
        r"\bcash on delivery\b|\bcod\b|\bpay(?:s|ing|ment)? on delivery\b",
        "Is there an order limit for cash on delivery?", replaces=("payment_gateway",), introduces=("cash_reconciliation",),
        risks=(RiskTemplate("Cash orders can be refused at the door", "medium",
            "The customer has not paid when the parcel ships.",
            "You pay for delivery both ways when an order is refused.",
            "How will you verify cash-on-delivery orders before dispatch?"),)),
    Capability("cash_reconciliation", "Cash Reconciliation", "Payments", "Matching courier cash to orders.",
        r"(?!x)x", "Who matches the courier's cash to orders?"),
    Capability("manual_payment", "Offline Payment Collection", "Payments", "Payment collected outside the website.",
        r"\bbank transfers?\b|\boffline payments?\b|\bpay(?:s|ing|ment)? (?:manually|offline|in person)\b",
        "How will customers pay, and how is payment recorded?", replaces=("payment_gateway",)),
    Capability("subscriptions", "Subscriptions", "Payments", "Recurring billing.",
        r"\bsubscriptions?\b|\brecurring\b|\bmonthly plans?\b", "What plans exist, and what happens when a payment fails?"),
    # --- Delivery ----------------------------------------------------------------------------
    Capability("delivery", "Delivery", "Delivery", "Getting orders to customers.",
        r"(?<!\bon )\bdeliver(?:y|ies|ed)\b(?! date)|\bshipping\b|\bshipments?\b|\bcouriers?\b|\bship(?:s|ped)? (?:to|across|within|nationwide|worldwide)\b",
        "Where do you deliver, who ships the orders, and who pays for it?"),
    # --- Content -----------------------------------------------------------------------------
    Capability("cms", "Content Editing", "Content", "Editing pages without a developer.",
        r"\bcms\b|\bblogs?\b|\b(?:edit|update|manage) (?:the |my |our )?(?:content|pages|website|site)\b", "Who will write and update the content?"),
    Capability("page_content", "Page Content", "Content", "The words and pictures on each page.",
        r"\b(?:about|contact|services|home) pages?\b|\bcopywriting\b|\b\d+ pages\b", "Which pages do you need, and who writes them?"),
    Capability("multilingual", "Multiple Languages", "Content", "The product in more than one language.",
        r"\bmulti-?lingual\b|\b(?:multiple|two|three|different) languages\b", "Which languages, and who translates?"),
    Capability("seo", "Search Visibility", "Content", "Being found on search engines.",
        r"\bseo\b|\brank(?:ing)? (?:on|in) google\b", "Which searches should bring people to you?"),
    # --- Bookings ----------------------------------------------------------------------------
    Capability("booking_calendar", "Booking Calendar", "Bookings", "Choosing a date and time.",
        r"\bcalendar\b|\bbook(?:s|ing|ings)?\b|\bappointments?\b|\breservations?\b|\btime slots?\b", "How long is a booking, and how far ahead can people book?"),
    Capability("availability", "Availability Rules", "Bookings", "When bookings are possible.",
        r"\bavailab(?:le|ility)\b|\bopening hours\b|\bworking hours\b", "When are you open, and who sets the exceptions?"),
    Capability("cancellations", "Cancellations", "Bookings", "Cancelling and rescheduling.",
        r"\bcancel(?:s|lations?|led)?\b|\breschedul\w+\b", "Until when can someone cancel for free?"),
    Capability("reminders", "Reminders", "Bookings", "Messages before an appointment.",
        r"\breminders?\b", "When should a reminder be sent, and by which channel?"),
    # --- Workspace ---------------------------------------------------------------------------
    Capability("dashboard", "Dashboard", "Workspace", "The first screen after signing in.",
        r"\bdashboards?\b", "Which three numbers matter most when someone signs in?"),
    Capability("roles", "Roles & Permissions", "Workspace", "Who may do what.",
        r"\b(?:user )?roles?\b|\bpermissions?\b|\bdifferent users\b", "Which roles exist, and what may each one not do?"),
    Capability("admin_panel", "Admin Panel", "Workspace", "Where your team runs the product.",
        r"\badmin(?:istrator|istration)?\b(?: panel| area)?|\bback ?office\b", "Who uses the admin panel, and what do they do there daily?"),
    Capability("reports", "Reports", "Workspace", "Exports and analytics.",
        r"\breport(?:s|ing)\b|\banalytics\b|\bexport (?:to|as)\b", "Which report do you need every week?"),
    Capability("integrations", "Integrations", "Workspace", "Connections to other systems.",
        r"\bintegrat\w+\b|\bapi\b|\bsync(?:s|ed)? with\b", "Which systems must connect, and do they offer an API?"),
    # --- Communication -----------------------------------------------------------------------
    Capability("notifications", "Notifications", "Communication", "Email, SMS or push messages.",
        r"\bnotif(?:y|ies|ications?)\b|\bemail (?:alerts?|updates?)\b|\bsms\b", "Which events should send a message, and to whom?"),
    Capability("customer_chat", "Customer Chat", "Communication", "Talking to customers directly.",
        r"\b(?:live )?chat(?:bot)?\b|\bwhats ?app (?:support|button|chat)\b", "Who answers messages, and how fast?"),
    Capability("contact_form", "Contact Form", "Communication", "Enquiries from visitors.",
        r"\bcontact (?:form|us)\b|\benquir(?:y|ies)\b", "Where should enquiries go?"),
    Capability("loyalty", "Loyalty Programme", "Customers", "Points and rewards for repeat customers.",
        r"\bloyalty\b|\breward points\b|\brewards?\b|\breferrals?\b", "How are points earned and spent?"),
]

CAPABILITIES: dict[str, Capability] = {c.key: c for c in _CAPS}
PATTERNS = {c.key: re.compile(c.pattern, re.I) for c in _CAPS}
# Capabilities that describe the project as a whole, most specific first.
PROJECT_KINDS = {
    "ecommerce_site": "ecommerce", "booking_site": "booking", "mobile_app": "mobile",
    "saas_app": "saas", "marketing_site": "website",
}

EDGES: list[Edge] = [
    Edge("ecommerce_site", "visual_style", "uses", "the storefront is built from the agreed design"),
    Edge("ecommerce_site", "ui_style", "uses", "the storefront follows the agreed interface style"),
    Edge("login", "registration", "requires", "only a registered customer can sign in"),
    Edge("password_recovery", "login", "requires", "recovery restores access to a login"),
    Edge("customer_profiles", "login", "requires", "a profile belongs to a signed-in customer"),
    Edge("loyalty", "registration", "requires", "points are stored against an account"),
    Edge("inventory", "categories", "requires", "stock is counted per catalogue product"),
    Edge("product_images", "categories", "uses", "each image belongs to a catalogue product"),
    Edge("search", "categories", "uses", "search looks through the catalogue"),
    Edge("reviews", "categories", "uses", "reviews are attached to catalogue products"),
    Edge("cart", "categories", "requires", "the cart holds catalogue products"),
    Edge("cart", "inventory", "uses", "the cart checks that items are in stock"),
    Edge("inventory", "payment_confirmation", "uses", "stock is reduced once a payment is confirmed"),
    Edge("checkout", "cart", "requires", "checkout turns the cart into an order"),
    Edge("checkout", "login", "uses", "checkout can reuse a signed-in customer's details"),
    Edge("checkout", "payment_gateway", "uses", "checkout hands the customer to the gateway to pay"),
    Edge("payment_confirmation", "payment_gateway", "requires", "confirmation is the gateway's own result"),
    Edge("refunds", "payment_gateway", "uses", "refunds are sent back through the gateway"),
    Edge("order_tracking", "checkout", "uses", "tracking starts when checkout creates an order"),
    Edge("order_tracking", "payment_confirmation", "uses", "an order moves to 'paid' when payment is confirmed"),
    Edge("order_tracking", "delivery", "uses", "tracking shows the delivery stage"),
    Edge("subscriptions", "payment_gateway", "requires", "recurring charges run through the gateway"),
    # Alternatives to a gateway
    Edge("order_message", "whatsapp_ordering", "requires", "the message is sent in the WhatsApp chat"),
    Edge("order_message", "cart", "uses", "the message lists what is in the cart"),
    Edge("manual_order_confirmation", "whatsapp_ordering", "requires", "a person confirms each WhatsApp order"),
    Edge("manual_payment", "manual_order_confirmation", "uses", "payment is requested after an order is accepted"),
    Edge("inventory", "manual_order_confirmation", "uses", "stock is reduced when a person confirms the order"),
    Edge("order_tracking", "manual_order_confirmation", "uses", "an order starts when a person confirms it"),
    Edge("refunds", "manual_payment", "uses", "refunds are returned the way the customer paid"),
    Edge("checkout", "whatsapp_ordering", "uses", "checkout opens WhatsApp instead of a payment page"),
    Edge("cash_on_delivery", "delivery", "requires", "the courier collects the cash"),
    Edge("checkout", "cash_on_delivery", "uses", "checkout offers cash on delivery"),
    Edge("cash_reconciliation", "cash_on_delivery", "requires", "courier cash is matched to orders"),
    Edge("refunds", "cash_reconciliation", "uses", "cash refunds need a recorded payment"),
    # Bookings, workspaces and content
    Edge("booking_calendar", "availability", "requires", "only open slots can be booked"),
    Edge("cancellations", "booking_calendar", "requires", "only an existing booking can be cancelled"),
    Edge("reminders", "booking_calendar", "requires", "reminders are sent for a booking"),
    Edge("reminders", "notifications", "uses", "reminders are sent as notifications"),
    Edge("booking_calendar", "payment_gateway", "uses", "a deposit may be taken when booking"),
    Edge("roles", "login", "requires", "permissions apply to signed-in users"),
    Edge("dashboard", "login", "requires", "the dashboard is shown after sign-in"),
    Edge("admin_panel", "roles", "uses", "only some roles may open the admin panel"),
    Edge("reports", "dashboard", "uses", "reports reuse the dashboard's figures"),
    Edge("page_content", "cms", "uses", "pages are edited in the content editor"),
    Edge("seo", "page_content", "uses", "search ranking depends on page content"),
    Edge("multilingual", "page_content", "uses", "each page needs a translation"),
    Edge("contact_form", "notifications", "uses", "an enquiry sends a message to your team"),
]
EDGE_WHY = {(e.source, e.target): e.why for e in EDGES}

SUGGESTED: dict[str, tuple[str, ...]] = {
    "ecommerce": (
        "registration", "login", "password_recovery", "categories", "inventory", "product_images",
        "cart", "checkout", "order_tracking", "payment_gateway", "payment_confirmation", "refunds", "delivery",
    ),
    "booking": ("registration", "login", "booking_calendar", "availability", "cancellations", "reminders", "notifications"),
    "saas": ("registration", "login", "password_recovery", "roles", "dashboard", "admin_panel", "reports", "notifications"),
    "mobile": ("registration", "login", "password_recovery", "notifications", "admin_panel"),
    "website": ("page_content", "cms", "contact_form", "seo"),
    "general": (),
}

_BUDGET = Topic("Budget", "budget", ("budget",), "The client has not said how much they can spend.",
    "Scope cannot be matched to money, so the quote may miss by a wide margin.",
    "What budget range have you set aside for this project?", "high")
_DEADLINE = Topic("Exact deadline", "deadline", ("deadline",), "No calendar date has been given.",
    "Work cannot be planned or prioritised against an unknown date.",
    "What exact date must this be live, and what happens if it slips?", "high")
_ACCOUNTS = Topic("User accounts", "registration", ("registration", "login"),
    "It is not known whether people need an account.",
    "Accounts affect sign-in, privacy and almost every later screen.",
    "Should customers create an account, or can they use the site as guests?")

TOPICS: dict[str, tuple[Topic, ...]] = {
    "ecommerce": (
        _BUDGET,
        Topic("Payment method", "payment_gateway", ("payment_gateway", "cash_on_delivery", "manual_payment", "whatsapp_ordering"),
            "The client has not said how customers will pay.",
            "Payment shapes checkout, order handling and refunds; a late decision means rework.",
            "How should customers pay: online, cash on delivery, or another way?", "high"),
        Topic("Product catalogue", "categories", ("categories",),
            "The number, type and grouping of products is unknown.",
            "Catalogue size drives data entry, navigation and photography effort.",
            "How many products will you launch with, and how are they grouped?"),
        _ACCOUNTS,
        Topic("Delivery", "delivery", ("delivery",), "Delivery areas, couriers and costs are not mentioned.",
            "Shipping cost and coverage change checkout and pricing.",
            "Where do you deliver, who ships the orders, and who pays for it?"),
        Topic("Refunds", "refunds", ("refunds",), "There is no refund or return policy.",
            "Undefined refunds lead to disputes and unplanned manual work.",
            "What is your refund and return policy?"),
        _DEADLINE,
    ),
    "booking": (
        _BUDGET,
        Topic("Opening hours and slots", "availability", ("availability",), "When bookings are possible is unknown.",
            "Slot rules are the core of the product.", "When are you open, and how long is each booking?", "high"),
        Topic("Cancellation policy", "cancellations", ("cancellations",), "No rule for cancelling or rescheduling.",
            "No-shows and disputes become manual work.", "Until when can someone cancel for free?"),
        _ACCOUNTS, _DEADLINE,
    ),
    "saas": (
        _BUDGET,
        Topic("User roles", "roles", ("roles", "admin_panel"), "Who uses the product, and what each may do, is unknown.",
            "Permissions are expensive to add later.", "Which roles exist, and what may each one not do?", "high"),
        Topic("Existing data", "integrations", ("integrations",), "It is not known whether data must be imported or synced.",
            "Migration work is easily missed in a quote.", "Which data or systems must this connect to?"),
        _DEADLINE,
    ),
    "mobile": (
        _BUDGET, _ACCOUNTS,
        Topic("Notifications", "notifications", ("notifications",), "It is not known what the app should notify people about.",
            "Push messages need extra services and permissions.", "Which events should send a message, and to whom?"),
        _DEADLINE,
    ),
    "website": (
        _BUDGET,
        Topic("Page content", "page_content", ("page_content",), "Which pages are needed, and who writes them, is unknown.",
            "Missing content is the most common cause of late websites.", "Which pages do you need, and who writes them?"),
        _DEADLINE,
    ),
    "general": (
        Topic("Core deliverable", "marketing_site", ("ecommerce_site", "booking_site", "saas_app", "mobile_app", "marketing_site"),
            "The message does not say what should be built.",
            "Nothing can be estimated until the deliverable is known.",
            "In one sentence, what should exist when this project is finished?", "high"),
        _BUDGET, _DEADLINE,
    ),
}
TOPIC_SEVERITY = {t.capability: t.severity for topics in TOPICS.values() for t in topics}
