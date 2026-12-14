# Security and support

## Reporting a vulnerability

Email support@ablion.ai privately with the plugin name, release or commit, Hermes Agent version, a description of the impact and minimal reproduction steps. Use synthetic data. Do not include tokens, private keys, prompts, user data or logs containing credentials. Please keep sensitive details out of public issues and pull requests.

## Reporting a bug or proposing a change

For non-sensitive problems, open a GitHub issue with the expected and observed behavior and a minimal example. Search existing issues first. To contribute, submit a focused pull request, explain the change and run the tests described in the README. Include a regression test for a fix.

## Runtime and release scope

This repository contains the complete plugin distribution. It is installed from source. The hosted ABLION API and the Hermes Agent runtime are separate services or projects and are not bundled. The MIT license is included in LICENSE.

The only runtime dependency outside the Python standard library is Hermes Agent 1.0.0 or later, declared in plugin.yaml. The plugin imports agent.secret_scope and tools.registry from that host. The ABLION provider plugin is optional and installed separately.

## Using the plugin

Follow the setup, usage and testing instructions in the [README](README.md). Keep the API key in the host's secret store. Review the network disclosure before sending data to a remote service. If a credential is exposed, revoke it, replace it and contact support using only a redacted description.
