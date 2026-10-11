import os

import uvicorn

uvicorn.run('nlq.api:app_factory', factory=True, host='0.0.0.0', port=int(os.environ.get('NLQ_PORT', '8100')))
