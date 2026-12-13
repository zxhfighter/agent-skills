# PinMe Deploy Skill

Deploy static frontend projects to PinMe (IPFS) with a single command.

## Features

- **Automatic Build**: Runs `npm run build` if a build script exists and no static directory is found
- **Directory Detection**: Automatically finds static directories (dist, build, out, public)
- **Dependency Management**: Checks for Node.js and PinMe CLI, installs PinMe if needed
- **Configuration Support**: Uses config files and environment variables for customization
- **Security**: Validates project paths and prevents path traversal
- **Robust Error Handling**: Comprehensive error handling and logging
- **Modular Design**: Clean, modular code structure

## Installation

### Prerequisites

- Python 3.7+
- Node.js 16.13.0+

### Setup

1. **Clone the repository** (if not already part of your OpenClaw workspace):
   ```bash
   git clone <repository-url>
   cd skills/pinme-deploy
   ```

2. **Install dependencies** (if using as a standalone tool):
   ```bash
   # No additional Python dependencies required
   ```

## Usage

### Basic Usage

Run the deployment script from your project directory:

```bash
python3 scripts/deploy.py
```

Or specify a project path:

```bash
python3 scripts/deploy.py /path/to/your/project
```

### Configuration

#### Configuration Files

Create a `pinme.json` or `.pinme.json` file in your project directory:

```json
{
  "build_command": "npm run build:prod",
  "static_dir": "dist",
  "app_key": "your-pinme-app-key",
  "timeout": 600,
  "verbose": true
}
```

#### Environment Variables

You can also use environment variables:

- `PINME_APP_KEY`: Your PinMe AppKey
- `PINME_BUILD_COMMAND`: Custom build command
- `PINME_STATIC_DIR`: Static directory to deploy
- `PINME_VERBOSE`: Enable verbose logging (true/false)

### Example

```bash
# Set AppKey via environment variable
export PINME_APP_KEY="your-app-key"

# Run deployment
python3 scripts/deploy.py
```

## Workflow

1. **Preparation**: Ensure your project is a static site or single-page app (SPA)
2. **Deployment**: Execute the deployment script
3. **Preview**: Share the generated `https://pinme.eth.limo/#/preview/*` URL

## Supported Frameworks

- React (Create React App, Vite)
- Vue.js (Vue CLI, Vite)
- Next.js (static export mode)
- Angular
- Any static site generator (Gatsby, Hugo, etc.)

## Troubleshooting

### Common Issues

- **404 on Sub-routes**: Switch your frontend router to **Hash Mode**
- **Missing AppKey**: Basic upload works without an AppKey, but for custom domains or persistent management, set `app_key` in config or `PINME_APP_KEY` environment variable
- **Size Limits**: Single file 200MB, total directory 1GB
- **Permission Errors**: Try running with `sudo` if you get permission errors when installing PinMe

### Logs

Logs are generated with timestamps and severity levels. To enable verbose logging, set `verbose: true` in config or `PINME_VERBOSE=true` in environment.

## Testing

Run the test suite:

```bash
# From the pinme-deploy directory
python -m pytest tests/ -v
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request

## License

MIT
