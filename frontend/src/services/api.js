import { STORAGE_KEYS, API_BASE_URL } from '../utils/constants';

/**
 * Fetch wrapper with authorization headers and JSON handling.
 */
class ApiClient {
  constructor(baseUrl = API_BASE_URL) {
    this.baseUrl = baseUrl;
  }

  getToken() {
    return localStorage.getItem(STORAGE_KEYS.AUTH_TOKEN);
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const token = this.getToken();

    const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;

    const headers = {
      Accept: 'application/json, */*',
      ...options.headers,
    };

    if (!isFormData && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    } else if (isFormData) {
      delete headers['Content-Type'];
    }

    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    const config = {
      ...options,
      headers,
    };

    try {
      const response = await fetch(url, config);
      return await this._parseResponse(response, endpoint, options);
    } catch (error) {
      // Automatic localhost port fallback: if port 8001 fails, try port 8000, and vice-versa
      const isNetworkFail =
        (error instanceof TypeError && (error.message?.toLowerCase().includes('fetch') || !error.status)) ||
        error.name === 'NetworkError';

      if (isNetworkFail) {
        let altBase = null;
        if (this.baseUrl.includes(':8001')) {
          altBase = this.baseUrl.replace(':8001', ':8000');
        } else if (this.baseUrl.includes(':8000')) {
          altBase = this.baseUrl.replace(':8000', ':8001');
        }

        if (altBase) {
          try {
            const altUrl = `${altBase}${endpoint}`;
            const altResponse = await fetch(altUrl, config);
            this.baseUrl = altBase; // permanently adopt the working backend port
            return await this._parseResponse(altResponse, endpoint, options);
          } catch (_) {
            // Keep original error flow if alternate port is also unreachable
          }
        }

        const networkError = new Error(
          'Unable to reach the CareAI backend server. The cloud instance may be waking up from sleep (~30-45s) or your network is offline. Please retry in a few moments.'
        );
        networkError.originalError = error;
        networkError.isNetworkError = true;
        throw networkError;
      }
      throw error;
    }
  }

  async _parseResponse(response, endpoint, options = {}) {
    // Handle 401 Unauthorized token expiry
    if (response.status === 401 && !endpoint.includes('/auth/login')) {
      localStorage.removeItem(STORAGE_KEYS.AUTH_TOKEN);
      localStorage.removeItem(STORAGE_KEYS.USER_DATA);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('auth:unauthorized'));
      }
    }

    if (options.responseType === 'blob') {
      if (!response.ok) {
        const errorText = await response.text().catch(() => '');
        throw new Error(errorText || `Download failed with status ${response.status}`);
      }
      return await response.blob();
    }

    const data = await response.json().catch(() => null);

    if (!response.ok) {
      let errorMessage = `Request failed with status ${response.status}`;
      if (data?.detail) {
        if (Array.isArray(data.detail)) {
          errorMessage = data.detail.map((err) => err.msg || JSON.stringify(err)).join(', ');
        } else if (typeof data.detail === 'string') {
          errorMessage = data.detail;
        } else {
          errorMessage = JSON.stringify(data.detail);
        }
      } else if (data?.message) {
        errorMessage = data.message;
      }
      const error = new Error(errorMessage);
      error.status = response.status;
      error.data = data;
      throw error;
    }

    return data;
  }

  get(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'GET' });
  }

  post(endpoint, body, options = {}) {
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
    return this.request(endpoint, {
      ...options,
      method: 'POST',
      body: isFormData ? body : (typeof body === 'string' ? body : JSON.stringify(body)),
    });
  }

  put(endpoint, body, options = {}) {
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
    return this.request(endpoint, {
      ...options,
      method: 'PUT',
      body: isFormData ? body : (typeof body === 'string' ? body : JSON.stringify(body)),
    });
  }

  patch(endpoint, body, options = {}) {
    const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
    return this.request(endpoint, {
      ...options,
      method: 'PATCH',
      body: isFormData ? body : (typeof body === 'string' ? body : (body !== undefined ? JSON.stringify(body) : undefined)),
    });
  }

  delete(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'DELETE' });
  }

}

export const api = new ApiClient();
export default api;
