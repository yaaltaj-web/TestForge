import { ApiClient } from "../api/ApiClient";
import { AppUser, type AppUserJson } from "../models/AppUser";

export interface AuthResult {
  user: AppUser;
  token: string;
}

interface RawAuthResponse {
  user: AppUserJson;
  token: string;
  token_type: string;
}

export class AuthApi {
  private readonly client: ApiClient;

  constructor(client: ApiClient = ApiClient.getInstance()) {
    this.client = client;
  }

  async register(name: string, email: string, password: string): Promise<AuthResult> {
    const res = await this.client.post<RawAuthResponse>("/auth/register", {
      name,
      email,
      password,
    });
    return {
      user: AppUser.fromJson(res.user),
      token: res.token,
    };
  }

  async login(email: string, password: string): Promise<AuthResult> {
    const res = await this.client.post<RawAuthResponse>("/auth/login", {
      email,
      password,
    });
    return {
      user: AppUser.fromJson(res.user),
      token: res.token,
    };
  }

  async me(): Promise<AppUser> {
    const res = await this.client.get<AppUserJson>("/auth/me");
    return AppUser.fromJson(res);
  }

  async updateProfile(name: string): Promise<AppUser> {
    const res = await this.client.put<AppUserJson>("/auth/profile", { name });
    return AppUser.fromJson(res);
  }

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await this.client.put<{ message: string }>("/auth/password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  async logout(): Promise<void> {
    await this.client.post<{ message: string }>("/auth/logout");
  }
}
