FROM zaur-hermes:validation-37002153
USER 0:0
RUN rm -f /usr/share/python-wheels/pip-*.whl /usr/share/python-wheels/setuptools-*.whl \
    && rm -rf /usr/lib/python3.12/ensurepip /usr/lib/python3.12/venv \
    && test ! -e /usr/share/python-wheels/pip-24.0-py3-none-any.whl \
    && test ! -e /usr/lib/python3.12/venv
USER 10001:10001
