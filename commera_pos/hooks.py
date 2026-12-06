app_name = "commera_pos"
app_title = "Commera POS"
app_publisher = "Rahul Agrawal"
app_description = "Touch-first Point of Sale inside the Commera dashboard"
app_email = "12agrawalrahul@gmail.com"
app_license = "mit"

required_apps = ["commera", "erpnext"]
commera_api_version = [1]
commera_plugin_title = "Commera POS"

after_install = "commera_pos.install.after_install"
after_migrate = "commera_pos.install.after_install"

clear_voice_catalog = "commera_pos.voice.catalog.clear_voice_catalog"
doc_events = {
	"Item": {
		"on_update": clear_voice_catalog,
		"on_trash": [
			clear_voice_catalog,
			"commera_pos.commera_pos.doctype.commera_pos_item_alias.commera_pos_item_alias.delete_item_aliases",
		],
		"after_rename": clear_voice_catalog,
	},
	"Item Price": {"on_update": clear_voice_catalog, "on_trash": clear_voice_catalog},
	"POS Profile": {"on_update": clear_voice_catalog},
}

scheduler_events = {"daily": ["commera_pos.voice.review.delete_old_voice_audio"]}
