### Commera POS

Touch-first Point of Sale inside the Commera dashboard

### Installation

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch develop
bench install-app commera_pos
```

Build the dashboard plugin with `bench build --app commera_pos`. For local demo data, run
`bench --site <site> execute commera_pos.demo.setup_demo`.

### License

mit
